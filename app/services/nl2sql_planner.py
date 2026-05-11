from dataclasses import dataclass

from app.services.schema_service import load_schema_snapshot
from app.services.term_mapping_service import load_term_mapping

DEFAULT_TERM_TO_COLUMN = {
    "学号": "student_no",
    "工号": "teacher_no",
}

TABLE_ALIASES = {
    "students": ["学生", "student"],
    "teachers": ["教师", "老师", "teacher"],
    "courses": ["课程", "course"],
    "departments": ["院系", "学院", "department"],
    "majors": ["专业", "major"],
    "classes": ["班级", "class"],
    "terms": ["学期", "term"],
}


@dataclass
class SqlPlan:
    intent: str
    sql_candidate: str
    risk_level: str
    reasoning_summary: str
    table_name: str
    matched_columns: list[str]


def build_sql_plan(user_text: str) -> SqlPlan:
    normalized = user_text.lower()
    # Schema snapshot is used as planner context to avoid brittle fixed SQL templates.
    schema = load_schema_snapshot()
    term_mapping = _resolved_term_mapping()
    table_name = _select_target_table(user_text, schema)
    matched_columns = _match_columns(user_text, schema.get(table_name, []), term_mapping)
    key_column = _pick_key_column(user_text, schema.get(table_name, []), term_mapping)

    if any(word in normalized for word in ["删除", "delete", "移除"]):
        return SqlPlan(
            intent="delete",
            sql_candidate=f"DELETE FROM {table_name} WHERE {key_column} = :{key_column}",
            risk_level="high",
            reasoning_summary=f"识别到删除意图，基于 Schema 选择表 {table_name} 并按 {key_column} 精确删除。",
            table_name=table_name,
            matched_columns=matched_columns,
        )
    if any(word in normalized for word in ["更新", "修改", "update"]):
        set_column = matched_columns[0] if matched_columns else _pick_update_column(
            schema.get(table_name, [])
        )
        return SqlPlan(
            intent="update",
            sql_candidate=f"UPDATE {table_name} SET {set_column} = :{set_column} WHERE {key_column} = :{key_column}",
            risk_level="medium",
            reasoning_summary=f"识别到更新意图，基于 Schema 选择表 {table_name} 并更新字段 {set_column}。",
            table_name=table_name,
            matched_columns=matched_columns,
        )
    if any(word in normalized for word in ["新增", "创建", "insert"]):
        insert_columns = _pick_insert_columns(schema.get(table_name, []))
        return SqlPlan(
            intent="insert",
            sql_candidate=f"INSERT INTO {table_name}({', '.join(insert_columns)}) VALUES({', '.join(f':{c}' for c in insert_columns)})",
            risk_level="medium",
            reasoning_summary=f"识别到新增意图，基于 Schema 选择表 {table_name} 并构造插入模板。",
            table_name=table_name,
            matched_columns=matched_columns,
        )

    return SqlPlan(
        intent="select",
        sql_candidate=f"SELECT * FROM {table_name} WHERE {key_column} = :{key_column} LIMIT 20",
        risk_level="low",
        reasoning_summary=f"默认按查询意图处理，基于 Schema 选择表 {table_name} 并按 {key_column} 检索。",
        table_name=table_name,
        matched_columns=matched_columns,
    )


def _select_target_table(user_text: str, schema: dict[str, list[str]]) -> str:
    if not schema:
        return "students"

    text_lower = user_text.lower()
    best_table = next(iter(schema.keys()))
    best_score = -1
    for table_name, columns in schema.items():
        score = 0
        # Weighted scoring: domain aliases have higher priority than raw field hits.
        aliases = TABLE_ALIASES.get(table_name, [])
        score += sum(2 for alias in aliases if alias in user_text or alias in text_lower)
        score += sum(1 for col in columns if col.lower() in text_lower)
        if score > best_score:
            best_score = score
            best_table = table_name
    return best_table


def _match_columns(user_text: str, columns: list[str], term_mapping: dict[str, str]) -> list[str]:
    text_lower = user_text.lower()
    matched: list[str] = []
    for col in columns:
        if col.lower() in text_lower:
            matched.append(col)
    for term, col in term_mapping.items():
        if term in user_text and col in columns and col not in matched:
            matched.append(col)
    return matched


def _pick_key_column(user_text: str, columns: list[str], term_mapping: dict[str, str]) -> str:
    # Priority order keeps generated SQL deterministic for follow-up tool stages.
    for term, col in term_mapping.items():
        if term in user_text and col in columns:
            return col
    for candidate in ["student_no", "teacher_no", "course_code", "id"]:
        if candidate in columns:
            return candidate
    for col in columns:
        if col.endswith("_id"):
            return col
    return columns[0] if columns else "id"


def _pick_update_column(columns: list[str]) -> str:
    for candidate in ["status", "updated_at", "student_name", "teacher_name", "course_name"]:
        if candidate in columns:
            return candidate
    for col in columns:
        if not col.endswith("_id"):
            return col
    return columns[0] if columns else "status"


def _pick_insert_columns(columns: list[str]) -> list[str]:
    blocked = {"created_at", "updated_at"}
    selected = [col for col in columns if col not in blocked][:4]
    if not selected:
        selected = ["id"]
    return selected


def _resolved_term_mapping() -> dict[str, str]:
    mapping = load_term_mapping()
    if not mapping:
        return DEFAULT_TERM_TO_COLUMN
    return mapping
