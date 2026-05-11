import re
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import text

from app.db.session import business_engine


@dataclass
class WriteExecutionResult:
    success: bool
    intent: str
    table_name: str
    affected_rows: int
    before_rows: list[dict]
    after_rows: list[dict]
    message: str


def build_write_params(user_content: str, sql_text: str) -> dict:
    """根据自然语言与 SQL 占位符做最小参数推断。"""
    params: dict[str, str] = {}
    placeholders = re.findall(r":([a-zA-Z_][a-zA-Z0-9_]*)", sql_text)
    if not placeholders:
        return params

    number_match = re.search(r"\d{4,}", user_content)
    for name in placeholders:
        lower = name.lower()
        if lower in {"student_no", "teacher_no", "course_code", "id"} and number_match:
            params[name] = number_match.group(0)
        elif lower == "status":
            if "毕业" in user_content:
                params[name] = "毕业"
            elif "在读" in user_content:
                params[name] = "在读"
            else:
                params[name] = "在读"
        elif name not in params:
            params[name] = "test_value"
    return params


def execute_write_with_snapshot(sql_text: str, params: dict) -> WriteExecutionResult:
    """执行写操作并抓取前后快照，供审计与回滚使用。"""
    normalized = sql_text.strip().lower()
    if normalized.startswith("update"):
        return _execute_update_with_snapshot(sql_text, params)
    if normalized.startswith("delete"):
        return _execute_delete_with_snapshot(sql_text, params)
    if normalized.startswith("insert"):
        return _execute_insert_with_snapshot(sql_text, params)
    return WriteExecutionResult(
        success=False,
        intent="unknown",
        table_name="",
        affected_rows=0,
        before_rows=[],
        after_rows=[],
        message="仅支持 INSERT/UPDATE/DELETE 写操作。",
    )


def _execute_update_with_snapshot(sql_text: str, params: dict) -> WriteExecutionResult:
    match = re.search(r"update\s+([a-zA-Z0-9_]+)\s+set\s+.+\swhere\s+(.+)$", sql_text, re.IGNORECASE)
    if not match:
        return WriteExecutionResult(False, "update", "", 0, [], [], "UPDATE 语句解析失败。")
    table_name = match.group(1)
    where_clause = match.group(2)
    select_sql = f"SELECT * FROM {table_name} WHERE {where_clause} LIMIT 20"

    with business_engine.begin() as connection:
        before_rows = [_normalize_row(dict(row)) for row in connection.execute(text(select_sql), params).mappings().fetchall()]
        result = connection.execute(text(sql_text), params)
        after_rows = [_normalize_row(dict(row)) for row in connection.execute(text(select_sql), params).mappings().fetchall()]

    affected = int(result.rowcount or 0)
    return WriteExecutionResult(
        success=True,
        intent="update",
        table_name=table_name,
        affected_rows=affected,
        before_rows=before_rows,
        after_rows=after_rows,
        message=f"UPDATE 执行成功，影响 {affected} 行。",
    )


def _execute_delete_with_snapshot(sql_text: str, params: dict) -> WriteExecutionResult:
    match = re.search(r"delete\s+from\s+([a-zA-Z0-9_]+)\s+where\s+(.+)$", sql_text, re.IGNORECASE)
    if not match:
        return WriteExecutionResult(False, "delete", "", 0, [], [], "DELETE 语句解析失败。")
    table_name = match.group(1)
    where_clause = match.group(2)
    select_sql = f"SELECT * FROM {table_name} WHERE {where_clause} LIMIT 20"

    with business_engine.begin() as connection:
        before_rows = [_normalize_row(dict(row)) for row in connection.execute(text(select_sql), params).mappings().fetchall()]
        result = connection.execute(text(sql_text), params)

    affected = int(result.rowcount or 0)
    return WriteExecutionResult(
        success=True,
        intent="delete",
        table_name=table_name,
        affected_rows=affected,
        before_rows=before_rows,
        after_rows=[],
        message=f"DELETE 执行成功，影响 {affected} 行。",
    )


def _execute_insert_with_snapshot(sql_text: str, params: dict) -> WriteExecutionResult:
    match = re.search(r"insert\s+into\s+([a-zA-Z0-9_]+)\s*\(", sql_text, re.IGNORECASE)
    table_name = match.group(1) if match else ""
    with business_engine.begin() as connection:
        result = connection.execute(text(sql_text), params)

    affected = int(result.rowcount or 0)
    return WriteExecutionResult(
        success=True,
        intent="insert",
        table_name=table_name,
        affected_rows=affected,
        before_rows=[],
        after_rows=[_normalize_row(params)],
        message=f"INSERT 执行成功，影响 {affected} 行。",
    )


def _normalize_row(row: dict) -> dict:
    """将日期等非常见 JSON 类型转成字符串，保证快照可入库。"""
    normalized: dict = {}
    for key, value in row.items():
        if isinstance(value, (datetime, date)):
            normalized[key] = value.isoformat()
        else:
            normalized[key] = value
    return normalized
