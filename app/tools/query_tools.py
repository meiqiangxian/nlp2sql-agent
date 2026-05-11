import re
from dataclasses import dataclass

from sqlalchemy import text

from app.db.session import business_engine


def extract_query_identifier(user_text: str) -> str | None:
    """从自然语言中抽取学号(长数字)或用户提到的中文姓名/称呼，供 :q 或回查学号/工号。"""

    def _fix_score_phrase_name(raw: str) -> str:
        # 避免「生张三的分数」被 (.+)的(分数) 吃成整段「生张三」：常见姓名为后两字。
        if len(raw) == 3 and raw.startswith("生"):
            return raw[1:]
        return raw

    m = re.search(r"\d{4,}", user_text)
    if m:
        return m.group(0)
    # 「学生/学员」到下一个「的」之间为人名，避免 的/分 等继续字符类[\u4e00-\u9fff]被吃进姓名。
    m = re.search(r"学(?:生|员)([\u4e00-\u9fff]{2,4}?)的", user_text)
    if m and len(m.group(1)) >= 2:
        return m.group(1)
    m = re.search(r"学(?:生|员)([\u4e00-\u9fff]{2,4})(?:分数|成绩|绩点|总评)", user_text)
    if m:
        return m.group(1)
    m = re.search(r"名(?:为|字|叫)\s*([\u4e00-\u9fff]{2,4})", user_text)
    if m:
        return m.group(1)
    for hit in reversed(
        list(re.finditer(r"([\u4e00-\u9fff]{2,4})的(?:分数|成绩|绩点|总评)", user_text))
    ):
        return _fix_score_phrase_name(hit.group(1))
    return None


def _lookup_one_no_by_name(
    table: str, name_column: str, no_column: str, person_name: str
) -> str | None:
    if not person_name or len(person_name) < 2:
        return None
    # 用参数化子查询在业务库解析姓名 -> 学号/工号，供 WHERE student_no = :student_no 等。
    q = text(
        f"SELECT {no_column} AS no_val FROM {table} "
        f"WHERE {name_column} = :n LIMIT 2"
    )
    try:
        with business_engine.connect() as connection:
            rows = [dict(r) for r in connection.execute(q, {"n": person_name}).mappings().fetchall()]
    except Exception:
        return None
    if len(rows) == 1:
        return str(rows[0]["no_val"])
    return None


@dataclass
class QueryExecutionResult:
    success: bool
    row_count: int
    rows: list[dict]
    message: str


def build_query_params(user_content: str, sql_text: str) -> dict:
    """根据用户自然语言与 SQL 形参名做最小参数推断。"""
    params: dict[str, str] = {}
    placeholders = re.findall(r":([a-zA-Z_][a-zA-Z0-9_]*)", sql_text)
    if not placeholders:
        return params

    # 连续数字：学号/工号/各类主键 ID 常见形态
    number_match = re.search(r"\d{4,}", user_content)
    # 较短数字：如单表主键 id=1
    small_id_match = re.search(r"\b(\d{1,6})\b", user_content)
    id_text = extract_query_identifier(user_content)

    for name in placeholders:
        lower = name.lower()
        if lower in {"student_no", "teacher_no", "course_code"} and number_match:
            params[name] = number_match.group(0)
        elif lower == "id" and number_match:
            params[name] = number_match.group(0)
        elif lower.endswith("_id") and number_match:
            # 如 schedule_id / offering_id：用户话里出现长数字时优先绑定
            params[name] = number_match.group(0)
        elif lower.endswith("_id") and small_id_match:
            # 否则用话里第一个较短数字兜底，避免 SQLAlchemy 报缺省 bind
            params[name] = small_id_match.group(1)
        elif lower == "q" and id_text:
            # 成绩重写 SQL 等：同一占位符在姓名/学号两列上各比较一次
            params[name] = id_text

    for name in placeholders:
        if name in params:
            continue
        lower = name.lower()
        if lower in {"student_no", "course_code", "teacher_no"} and id_text and not id_text.isdigit():
            if lower == "student_no" and re.fullmatch(r"[\u4e00-\u9fff]{2,4}", id_text):
                no = _lookup_one_no_by_name("students", "student_name", "student_no", id_text)
                if no:
                    params[name] = no
            elif lower == "teacher_no" and re.fullmatch(r"[\u4e00-\u9fff]{2,4}", id_text):
                no = _lookup_one_no_by_name("teachers", "teacher_name", "teacher_no", id_text)
                if no:
                    params[name] = no
    return params


def execute_readonly_select(sql_text: str, params: dict, *, max_rows: int = 20) -> QueryExecutionResult:
    """仅执行只读查询，避免在流式回答阶段误写业务库。"""
    normalized = sql_text.strip().lower()
    if not normalized.startswith("select"):
        return QueryExecutionResult(
            success=False,
            row_count=0,
            rows=[],
            message="当前仅允许执行 SELECT 语句。",
        )

    try:
        with business_engine.connect() as connection:
            result = connection.execute(text(sql_text), params)
            rows = [dict(row) for row in result.mappings().fetchmany(max_rows)]
        return QueryExecutionResult(
            success=True,
            row_count=len(rows),
            rows=rows,
            message=f"查询成功，返回 {len(rows)} 行（最多展示 {max_rows} 行）。",
        )
    except Exception as exc:
        return QueryExecutionResult(
            success=False,
            row_count=0,
            rows=[],
            message=f"查询执行失败：{exc}",
        )
