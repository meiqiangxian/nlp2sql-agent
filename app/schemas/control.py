from pydantic import BaseModel, Field


class SessionCreateRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    user_id: str = Field(min_length=1, max_length=64)
    tenant_id: str = Field(default="default", min_length=1, max_length=64)
    status: str = Field(default="active", min_length=1, max_length=32)


class MessageCreateRequest(BaseModel):
    message_id: str = Field(min_length=1, max_length=64)
    session_id: str = Field(min_length=1, max_length=64)
    role: str = Field(min_length=1, max_length=32)
    content: str = Field(min_length=1)


class OperationCreateRequest(BaseModel):
    operation_id: str = Field(min_length=1, max_length=64)
    session_id: str = Field(min_length=1, max_length=64)
    user_id: str = Field(min_length=1, max_length=64)
    intent: str = Field(min_length=1, max_length=32)
    sql_text: str = Field(min_length=1)
    params_json: dict = Field(default_factory=dict)
    tx_id: str | None = Field(default=None, max_length=64)
    risk_level: str = Field(default="low", min_length=1, max_length=16)
    affected_rows: int = Field(default=0, ge=0)
    status: str = Field(default="success", min_length=1, max_length=32)


class RollbackExecuteRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    user_id: str = Field(min_length=1, max_length=64)
    rollback_sql: str = Field(min_length=1)
    rollback_params_json: dict = Field(default_factory=dict)
    execute_sql: bool = False
    rollback_id: str | None = Field(default=None, max_length=64)


class ChatMessageCreateRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    user_id: str = Field(min_length=1, max_length=64)
    content: str = Field(min_length=1)
    message_id: str | None = Field(default=None, max_length=64)
