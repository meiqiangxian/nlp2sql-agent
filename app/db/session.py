from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

settings = get_settings()

def build_database_url(
    *, host: str, port: int, user: str, password: str, database: str
) -> str:
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{database}?charset=utf8mb4"

business_database_url = build_database_url(
    host=settings.mysql_host,
    port=settings.mysql_port,
    user=settings.mysql_user,
    password=settings.mysql_password,
    database=settings.mysql_database,
)

agent_database_url = build_database_url(
    host=settings.resolved_agent_mysql_host,
    port=settings.resolved_agent_mysql_port,
    user=settings.resolved_agent_mysql_user,
    password=settings.resolved_agent_mysql_password,
    database=settings.resolved_agent_mysql_database,
)

business_engine = create_engine(
    business_database_url,
    echo=settings.mysql_echo,
    pool_pre_ping=True,
)

agent_engine = create_engine(
    agent_database_url,
    echo=settings.mysql_echo,
    pool_pre_ping=True,
)

# Backward-compatible alias; existing code expects `engine` for agent control tables.
engine = agent_engine

BusinessSessionLocal = sessionmaker(
    bind=business_engine, autoflush=False, autocommit=False, class_=Session
)
SessionLocal = sessionmaker(bind=agent_engine, autoflush=False, autocommit=False, class_=Session)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
