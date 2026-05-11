from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "mysql-nl-agent"
    app_env: str = "dev"
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = ""
    mysql_database: str = "agent_control"
    mysql_echo: bool = False
    agent_mysql_host: str | None = None
    agent_mysql_port: int | None = None
    agent_mysql_user: str | None = None
    agent_mysql_password: str | None = None
    agent_mysql_database: str | None = None

    # 规划模式：rule | llm | auto。默认 llm，失败自动回退到规则规划。
    planner_mode: str = "llm"
    llm_planning_url: str = ""
    llm_planning_api_key: str = ""
    llm_planning_model: str = ""
    llm_planning_timeout_seconds: int = 30

    @property
    def resolved_agent_mysql_host(self) -> str:
        return self.agent_mysql_host or self.mysql_host

    @property
    def resolved_agent_mysql_port(self) -> int:
        return self.agent_mysql_port or self.mysql_port

    @property
    def resolved_agent_mysql_user(self) -> str:
        return self.agent_mysql_user or self.mysql_user

    @property
    def resolved_agent_mysql_password(self) -> str:
        if self.agent_mysql_password is None:
            return self.mysql_password
        return self.agent_mysql_password

    @property
    def resolved_agent_mysql_database(self) -> str:
        return self.agent_mysql_database or "agent_control"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
