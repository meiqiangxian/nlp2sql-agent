import asyncio
from collections.abc import AsyncGenerator
from dataclasses import dataclass
from uuid import uuid4

from sqlalchemy.orm import Session

from app.repositories.control_repo import (
    create_message,
    create_operation,
    create_operation_snapshot,
    get_message_by_id,
    get_session_context,
)
from app.schemas.control import ChatMessageCreateRequest, MessageCreateRequest, OperationCreateRequest
from app.services.chat_stream_service import build_demo_answer, to_sse
from app.tools.execution_state_machine import resolve_execution_phase
from app.tools.planning_tools import run_planning_tools
from app.tools.query_tools import build_query_params, execute_readonly_select
from app.tools.write_tools import build_write_params, execute_write_with_snapshot


@dataclass
class ChatMessageEnvelope:
    session_id: str
    user_message_id: str
    response_message_id: str


def create_chat_message_tool(db: Session, payload: ChatMessageCreateRequest) -> ChatMessageEnvelope:
    # 先校验会话归属，避免不同用户之间串读/串写消息。
    get_session_context(db, session_id=payload.session_id, user_id=payload.user_id, limit=1)

    user_message_id = payload.message_id or uuid4().hex
    response_message_id = uuid4().hex

    create_message(
        db,
        MessageCreateRequest(
            message_id=user_message_id,
            session_id=payload.session_id,
            role="user",
            content=payload.content,
        ),
    )
    return ChatMessageEnvelope(
        session_id=payload.session_id,
        user_message_id=user_message_id,
        response_message_id=response_message_id,
    )


def load_user_message_tool(db: Session, session_id: str, user_id: str, message_id: str):
    # 先校验会话归属，再读取指定消息，保证 message_id 不能跨会话复用。
    get_session_context(db, session_id=session_id, user_id=user_id, limit=1)
    user_message = get_message_by_id(db, message_id=message_id, session_id=session_id)
    if user_message is None or user_message.role != "user":
        raise ValueError("User message not found.")
    return user_message


async def stream_chat_turn_tool(
    db: Session,
    *,
    session_id: str,
    user_id: str,
    user_content: str,
    response_message_id: str,
    confirmed: bool = False,
) -> AsyncGenerator[str, None]:
    yield to_sse("tool_status", {"stage": "intent_parse", "message": "正在解析意图"})
    await asyncio.sleep(0.05)

    planning = run_planning_tools(user_content)
    plan = planning.plan
    guard = planning.guard

    yield to_sse(
        "tool_status",
        {
            "stage": "nl2sql_plan",
            "message": "已生成 SQL 规划草案",
            "planner_source": planning.planner_source,
            "intent": plan.intent,
            "table_name": plan.table_name,
            "matched_columns": plan.matched_columns,
            "sql_candidate": plan.sql_candidate,
            "risk_level": plan.risk_level,
            "reasoning_summary": plan.reasoning_summary,
        },
    )
    await asyncio.sleep(0.05)

    yield to_sse(
        "tool_status",
        {"stage": "sql_guard", "message": guard.reason, "risk_level": guard.risk_level},
    )
    await asyncio.sleep(0.05)

    phase = resolve_execution_phase(
        allowed=guard.allowed, need_confirmation=guard.need_confirmation, confirmed=confirmed
    )
    yield to_sse(
        "tool_status",
        {"stage": "execution_phase", "phase": phase.phase, "message": phase.status_message},
    )
    await asyncio.sleep(0.05)

    if phase.need_confirmation:
        yield to_sse(
            "risk_confirm",
            {
                "need_confirmation": True,
                "risk_level": guard.risk_level,
                "sql_candidate": plan.sql_candidate,
                "reason": guard.reason,
            },
        )
        # 高风险写操作在当前回合先停住，等待前端带 confirmed=true 再继续。
        yield to_sse(
            "result",
            {
                "response_message_id": response_message_id,
                "summary": "执行阶段暂停，等待确认。",
                "intent": plan.intent,
                "table_name": plan.table_name,
                "matched_columns": plan.matched_columns,
                "sql_candidate": plan.sql_candidate,
                "risk_level": guard.risk_level,
                "phase": phase.phase,
                "planner_source": planning.planner_source,
            },
        )
        yield to_sse("done", {"response_message_id": response_message_id})
        return

    if not phase.can_execute:
        await asyncio.sleep(0.05)
        yield to_sse(
            "error",
            {"message": guard.reason, "intent": plan.intent, "sql_candidate": plan.sql_candidate},
        )
        yield to_sse("done", {"response_message_id": response_message_id})
        return

    write_execution_message = ""
    write_execution_summary: dict = {}
    query_result_preview: list[dict] = []
    query_execution_message = ""
    if plan.intent == "select":
        # 只读查询在确认通过后可直接执行，并把摘要结果透传给前端。
        query_params = build_query_params(user_content, plan.sql_candidate)
        query_result = execute_readonly_select(plan.sql_candidate, query_params, max_rows=10)
        query_result_preview = query_result.rows
        query_execution_message = query_result.message
        yield to_sse(
            "tool_status",
            {
                "stage": "readonly_select",
                "success": query_result.success,
                "row_count": query_result.row_count,
                "message": query_result.message,
            },
        )
        await asyncio.sleep(0.05)
    elif plan.intent in {"insert", "update", "delete"}:
        # 写操作只在确认通过后执行，并记录 operation + snapshot 审计数据。
        write_params = build_write_params(user_content, plan.sql_candidate)
        write_result = execute_write_with_snapshot(plan.sql_candidate, write_params)
        write_execution_message = write_result.message
        write_execution_summary = {
            "success": write_result.success,
            "intent": write_result.intent,
            "table_name": write_result.table_name,
            "affected_rows": write_result.affected_rows,
            "message": write_result.message,
        }
        operation_id = uuid4().hex
        create_operation(
            db,
            OperationCreateRequest(
                operation_id=operation_id,
                session_id=session_id,
                user_id=user_id,
                intent=write_result.intent,
                sql_text=plan.sql_candidate,
                params_json=write_params,
                risk_level=guard.risk_level,
                affected_rows=max(write_result.affected_rows, 0),
                status="success" if write_result.success else "failed",
            ),
        )
        create_operation_snapshot(
            db,
            snapshot_id=uuid4().hex,
            operation_id=operation_id,
            table_name=write_result.table_name or plan.table_name,
            before_image_json={"rows": write_result.before_rows},
            after_image_json={"rows": write_result.after_rows},
        )
        yield to_sse(
            "tool_status",
            {
                "stage": "write_execute",
                "success": write_result.success,
                "intent": write_result.intent,
                "affected_rows": write_result.affected_rows,
                "message": write_result.message,
            },
        )
        await asyncio.sleep(0.05)

    answer = (
        f"{build_demo_answer(user_content)}"
        f" 规划意图：{plan.intent}。"
        f" 候选 SQL：{plan.sql_candidate}。"
        f" 风险等级：{guard.risk_level}。"
        f" {query_execution_message}"
        f" {write_execution_message}"
    )
    for ch in answer:
        yield to_sse("token", {"delta": ch})
        await asyncio.sleep(0.01)

    yield to_sse(
        "result",
        {
            "response_message_id": response_message_id,
            "summary": "流式输出完成（Tool Orchestrator）",
            "intent": plan.intent,
            "table_name": plan.table_name,
            "matched_columns": plan.matched_columns,
            "sql_candidate": plan.sql_candidate,
            "risk_level": guard.risk_level,
            "phase": phase.phase,
            "planner_source": planning.planner_source,
            "query_preview": query_result_preview,
            "query_message": query_execution_message,
            "write_execution": write_execution_summary,
        },
    )
    yield to_sse("done", {"response_message_id": response_message_id})


def persist_assistant_message_tool(
    db: Session, session_id: str, response_message_id: str, content: str
) -> None:
    create_message(
        db,
        MessageCreateRequest(
            message_id=response_message_id,
            session_id=session_id,
            role="assistant",
            content=content,
        ),
    )
