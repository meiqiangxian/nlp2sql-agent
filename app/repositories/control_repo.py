from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.control import (
    AgentMessage,
    AgentOperation,
    AgentOperationSnapshot,
    AgentRollback,
    AgentSession,
)
from app.schemas.control import (
    MessageCreateRequest,
    OperationCreateRequest,
    SessionCreateRequest,
)


def create_session(db: Session, payload: SessionCreateRequest) -> AgentSession:
    entity = AgentSession(**payload.model_dump())
    db.add(entity)
    _commit_or_raise(db)
    db.refresh(entity)
    return entity


def create_message(db: Session, payload: MessageCreateRequest) -> AgentMessage:
    entity = AgentMessage(**payload.model_dump())
    db.add(entity)
    _commit_or_raise(db)
    db.refresh(entity)
    return entity


def get_message_by_id(db: Session, message_id: str, session_id: str) -> AgentMessage | None:
    return db.execute(
        select(AgentMessage).where(
            AgentMessage.message_id == message_id,
            AgentMessage.session_id == session_id,
        )
    ).scalar_one_or_none()


def create_operation(db: Session, payload: OperationCreateRequest) -> AgentOperation:
    entity = AgentOperation(**payload.model_dump())
    db.add(entity)
    _commit_or_raise(db)
    db.refresh(entity)
    return entity


def get_session_context(
    db: Session, session_id: str, user_id: str, limit: int = 10
) -> dict:
    session_entity = db.execute(
        select(AgentSession).where(
            AgentSession.session_id == session_id, AgentSession.user_id == user_id
        )
    ).scalar_one_or_none()
    if session_entity is None:
        raise ValueError("Session not found for this user.")

    messages = db.execute(
        select(AgentMessage)
        .where(AgentMessage.session_id == session_id)
        .order_by(desc(AgentMessage.created_at))
        .limit(limit)
    ).scalars()
    operations = db.execute(
        select(AgentOperation)
        .where(AgentOperation.session_id == session_id, AgentOperation.user_id == user_id)
        .order_by(desc(AgentOperation.created_at))
        .limit(limit)
    ).scalars()

    return {
        "session": session_entity,
        "messages": list(messages),
        "operations": list(operations),
    }


def get_latest_revertible_operation(
    db: Session, session_id: str, user_id: str
) -> AgentOperation | None:
    return db.execute(
        select(AgentOperation)
        .where(
            AgentOperation.session_id == session_id,
            AgentOperation.user_id == user_id,
            AgentOperation.intent.in_(["insert", "update", "delete"]),
            AgentOperation.status == "success",
        )
        .order_by(desc(AgentOperation.created_at))
        .limit(1)
    ).scalar_one_or_none()


def get_operation_by_scope(
    db: Session, operation_id: str, session_id: str, user_id: str
) -> AgentOperation | None:
    return db.execute(
        select(AgentOperation).where(
            AgentOperation.operation_id == operation_id,
            AgentOperation.session_id == session_id,
            AgentOperation.user_id == user_id,
        )
    ).scalar_one_or_none()


def create_rollback_record(
    db: Session, rollback_id: str, source_operation_id: str, rollback_sql: str, status: str
) -> AgentRollback:
    entity = AgentRollback(
        rollback_id=rollback_id,
        source_operation_id=source_operation_id,
        rollback_sql=rollback_sql,
        status=status,
    )
    db.add(entity)
    _commit_or_raise(db)
    db.refresh(entity)
    return entity


def mark_operation_rolled_back(db: Session, operation: AgentOperation) -> AgentOperation:
    operation.status = "rolled_back"
    _commit_or_raise(db)
    db.refresh(operation)
    return operation


def create_operation_snapshot(
    db: Session,
    *,
    snapshot_id: str,
    operation_id: str,
    table_name: str,
    before_image_json: dict | None,
    after_image_json: dict | None,
) -> AgentOperationSnapshot:
    entity = AgentOperationSnapshot(
        snapshot_id=snapshot_id,
        operation_id=operation_id,
        table_name=table_name,
        before_image_json=before_image_json,
        after_image_json=after_image_json,
    )
    db.add(entity)
    _commit_or_raise(db)
    db.refresh(entity)
    return entity


def _commit_or_raise(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("Record already exists or violates constraints.") from exc
