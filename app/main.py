import json
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import engine, get_db
from app.repositories.control_repo import (
    create_message,
    create_operation,
    create_session,
    create_rollback_record,
    get_message_by_id,
    get_latest_revertible_operation,
    get_operation_by_scope,
    get_session_context,
    mark_operation_rolled_back,
)
from app.schemas.control import (
    ChatMessageCreateRequest,
    MessageCreateRequest,
    OperationCreateRequest,
    RollbackExecuteRequest,
    SessionCreateRequest,
)
from app.services.chat_stream_service import to_sse
from app.services.rollback_service import execute_compensation_sql
from app.tools.chat_tools import (
    create_chat_message_tool,
    load_user_message_tool,
    persist_assistant_message_tool,
    stream_chat_turn_tool,
)

settings = get_settings()

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "app": settings.app_name,
        "env": settings.app_env,
    }


@app.get("/health/db")
def health_db() -> dict:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok", "database": "reachable"}


@app.post("/v1/sessions")
def create_session_api(payload: SessionCreateRequest, db: Session = Depends(get_db)) -> dict:
    try:
        entity = create_session(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"status": "ok", "session_id": entity.session_id}


@app.post("/v1/messages")
def create_message_api(payload: MessageCreateRequest, db: Session = Depends(get_db)) -> dict:
    try:
        entity = create_message(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"status": "ok", "message_id": entity.message_id}


@app.post("/v1/operations")
def create_operation_api(
    payload: OperationCreateRequest, db: Session = Depends(get_db)
) -> dict:
    try:
        entity = create_operation(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"status": "ok", "operation_id": entity.operation_id}


@app.get("/v1/sessions/{session_id}/context")
def get_session_context_api(
    session_id: str, user_id: str, limit: int = 10, db: Session = Depends(get_db)
) -> dict:
    try:
        context = get_session_context(db, session_id=session_id, user_id=user_id, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    messages = [
        {
            "message_id": message.message_id,
            "role": message.role,
            "content": message.content,
            "created_at": message.created_at.isoformat() if message.created_at else None,
        }
        for message in context["messages"]
    ]
    operations = [
        {
            "operation_id": operation.operation_id,
            "intent": operation.intent,
            "sql_text": operation.sql_text,
            "risk_level": operation.risk_level,
            "status": operation.status,
            "created_at": operation.created_at.isoformat() if operation.created_at else None,
        }
        for operation in context["operations"]
    ]
    return {
        "status": "ok",
        "session": {
            "session_id": context["session"].session_id,
            "user_id": context["session"].user_id,
            "tenant_id": context["session"].tenant_id,
            "status": context["session"].status,
        },
        "messages": messages,
        "operations": operations,
    }


@app.get("/v1/sessions/{session_id}/latest-revertible-operation")
def get_latest_revertible_operation_api(
    session_id: str, user_id: str, db: Session = Depends(get_db)
) -> dict:
    operation = get_latest_revertible_operation(db, session_id=session_id, user_id=user_id)
    if operation is None:
        return {"status": "ok", "operation": None}
    return {
        "status": "ok",
        "operation": {
            "operation_id": operation.operation_id,
            "intent": operation.intent,
            "sql_text": operation.sql_text,
            "params_json": operation.params_json,
            "tx_id": operation.tx_id,
            "risk_level": operation.risk_level,
            "affected_rows": operation.affected_rows,
            "created_at": operation.created_at.isoformat() if operation.created_at else None,
        },
    }


@app.post("/v1/operations/{operation_id}/rollback")
def rollback_operation_api(
    operation_id: str, payload: RollbackExecuteRequest, db: Session = Depends(get_db)
) -> dict:
    operation = get_operation_by_scope(
        db,
        operation_id=operation_id,
        session_id=payload.session_id,
        user_id=payload.user_id,
    )
    if operation is None:
        raise HTTPException(status_code=404, detail="Operation not found.")
    if operation.intent not in {"insert", "update", "delete"}:
        raise HTTPException(status_code=400, detail="Only write operations can be rolled back.")
    if operation.status != "success":
        raise HTTPException(status_code=400, detail="Only successful operations can be rolled back.")

    rollback_id = payload.rollback_id or uuid4().hex
    rollback_status = "recorded"
    affected_rows = 0

    if payload.execute_sql:
        try:
            affected_rows = execute_compensation_sql(
                payload.rollback_sql, payload.rollback_params_json
            )
            rollback_status = "executed"
        except Exception as exc:
            create_rollback_record(
                db,
                rollback_id=rollback_id,
                source_operation_id=operation_id,
                rollback_sql=payload.rollback_sql,
                status="failed",
            )
            raise HTTPException(status_code=500, detail=f"Rollback SQL execution failed: {exc}") from exc

    create_rollback_record(
        db,
        rollback_id=rollback_id,
        source_operation_id=operation_id,
        rollback_sql=payload.rollback_sql,
        status=rollback_status,
    )
    mark_operation_rolled_back(db, operation)

    return {
        "status": "ok",
        "rollback_id": rollback_id,
        "rollback_status": rollback_status,
        "execute_sql": payload.execute_sql,
        "affected_rows": affected_rows,
    }


@app.post("/v1/chat/messages")
def create_chat_message_api(payload: ChatMessageCreateRequest, db: Session = Depends(get_db)) -> dict:
    try:
        envelope = create_chat_message_tool(db, payload)
    except ValueError as exc:
        if "Session not found" in str(exc):
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {
        "status": "ok",
        "session_id": envelope.session_id,
        "message_id": envelope.user_message_id,
        "response_message_id": envelope.response_message_id,
    }


@app.get("/v1/chat/stream")
async def stream_chat_api(
    session_id: str,
    user_id: str,
    message_id: str,
    response_message_id: str,
    confirmed: bool = False,
    db: Session = Depends(get_db),
):
    try:
        user_message = load_user_message_tool(
            db, session_id=session_id, user_id=user_id, message_id=message_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    async def event_generator():
        answer_parts: list[str] = []
        try:
            # API layer keeps transport concerns only; tool orchestrator handles
            # planning and guard chain so it can be reused by non-HTTP agents.
            async for event in stream_chat_turn_tool(
                db,
                session_id=session_id,
                user_id=user_id,
                user_content=user_message.content,
                response_message_id=response_message_id,
                confirmed=confirmed,
            ):
                if event.startswith("event: token"):
                    # Persist the final assistant message reconstructed from token events.
                    data_part = event.split("data: ", 1)[1].strip()
                    delta = json.loads(data_part)["delta"]
                    answer_parts.append(delta)
                yield event

            persist_assistant_message_tool(
                db,
                session_id=session_id,
                response_message_id=response_message_id,
                content="".join(answer_parts),
            )
        except Exception as exc:
            yield to_sse("error", {"message": str(exc)})
            yield to_sse("done", {"response_message_id": response_message_id})

    return StreamingResponse(event_generator(), media_type="text/event-stream")
