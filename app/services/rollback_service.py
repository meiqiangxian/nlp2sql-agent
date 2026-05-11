from sqlalchemy import text

from app.db.session import business_engine


def execute_compensation_sql(sql_text: str, params: dict) -> int:
    with business_engine.begin() as connection:
        result = connection.execute(text(sql_text), params)
        return int(result.rowcount or 0)
