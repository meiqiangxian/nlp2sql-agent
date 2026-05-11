from sqlalchemy import create_engine, text

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import engine
from app.models import control  # noqa: F401


def _ensure_agent_database_exists() -> None:
    settings = get_settings()
    bootstrap_url = (
        f"mysql+pymysql://{settings.resolved_agent_mysql_user}:"
        f"{settings.resolved_agent_mysql_password}@"
        f"{settings.resolved_agent_mysql_host}:{settings.resolved_agent_mysql_port}"
        "/?charset=utf8mb4"
    )
    bootstrap_engine = create_engine(bootstrap_url, echo=settings.mysql_echo, pool_pre_ping=True)
    database_name = settings.resolved_agent_mysql_database

    with bootstrap_engine.begin() as connection:
        connection.execute(
            text(
                f"CREATE DATABASE IF NOT EXISTS `{database_name}` "
                "DEFAULT CHARACTER SET utf8mb4 DEFAULT COLLATE utf8mb4_general_ci"
            )
        )


def init_db() -> None:
    _ensure_agent_database_exists()
    Base.metadata.create_all(bind=engine)


if __name__ == "__main__":
    init_db()
    print("Database tables created/verified successfully.")
