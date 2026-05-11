from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import business_engine

settings = get_settings()


def load_schema_snapshot() -> dict[str, list[str]]:
    # Read schema at runtime so planner does not depend on hardcoded table/field names.
    # Use explicit aliases: some MySQL/driver combos expose INFORMATION_SCHEMA
    # columns as TABLE_NAME/COLUMN_NAME in the Row keys; aliases keep access stable.
    sql = text(
        """
        SELECT
            c.TABLE_NAME AS table_name,
            c.COLUMN_NAME AS column_name
        FROM information_schema.COLUMNS c
        WHERE c.TABLE_SCHEMA = :db_name
        ORDER BY c.TABLE_NAME, c.ORDINAL_POSITION
        """
    )
    snapshot: dict[str, list[str]] = {}
    with business_engine.connect() as connection:
        rows = connection.execute(sql, {"db_name": settings.mysql_database}).mappings()
        for row in rows:
            mapping = dict(row)
            # Fallback keys for drivers that preserve INFORMATION_SCHEMA casing.
            table = str(
                mapping.get("table_name")
                or mapping.get("TABLE_NAME")
                or next((v for k, v in mapping.items() if str(k).lower() == "table_name"), "")
            )
            column = str(
                mapping.get("column_name")
                or mapping.get("COLUMN_NAME")
                or next((v for k, v in mapping.items() if str(k).lower() == "column_name"), "")
            )
            if not table or not column:
                continue
            snapshot.setdefault(table, []).append(column)
    return snapshot


def build_schema_digest(*, max_tables: int = 8, max_cols_per_table: int = 14) -> str:
    """Compact schema text for LLM few-shot context (bounded size)."""
    snapshot = load_schema_snapshot()
    if not snapshot:
        return "(empty schema)"
    lines: list[str] = []
    for idx, (table_name, columns) in enumerate(snapshot.items()):
        if idx >= max_tables:
            break
        preview = ", ".join(columns[:max_cols_per_table])
        lines.append(f"{table_name}: {preview}")
    return "\n".join(lines)
