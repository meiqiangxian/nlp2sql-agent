import asyncio
import json
from collections.abc import AsyncGenerator

from app.services.nl2sql_planner import build_sql_plan
from app.services.sql_guard_service import evaluate_sql_risk


def to_sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def build_demo_answer(user_content: str) -> str:
    # 自然语言回复前缀：不再使用“演示模式”措辞，避免与真实规划/执行链路混淆。
    return (
        "我已收到你的请求。"
        f"你说的是：{user_content}。"
        "下面将结合规划结果与执行结果给出说明。"
    )


async def iter_chat_events(
    user_content: str, response_message_id: str
) -> AsyncGenerator[str, None]:
    yield to_sse("tool_status", {"stage": "intent_parse", "message": "正在解析意图"})
    await asyncio.sleep(0.05)

    plan = build_sql_plan(user_content)
    yield to_sse(
        "tool_status",
        {
            "stage": "nl2sql_plan",
            "message": "已生成 SQL 规划草案",
            "intent": plan.intent,
            "table_name": plan.table_name,
            "matched_columns": plan.matched_columns,
            "sql_candidate": plan.sql_candidate,
            "risk_level": plan.risk_level,
            "reasoning_summary": plan.reasoning_summary,
        },
    )
    await asyncio.sleep(0.05)

    guard = evaluate_sql_risk(plan.sql_candidate, plan.intent)
    yield to_sse(
        "tool_status",
        {"stage": "sql_guard", "message": guard.reason, "risk_level": guard.risk_level},
    )
    await asyncio.sleep(0.05)

    if guard.need_confirmation:
        yield to_sse(
            "risk_confirm",
            {
                "need_confirmation": True,
                "risk_level": guard.risk_level,
                "sql_candidate": plan.sql_candidate,
                "reason": guard.reason,
            },
        )
        await asyncio.sleep(0.05)

    if not guard.allowed:
        yield to_sse(
            "error",
            {
                "message": guard.reason,
                "intent": plan.intent,
                "sql_candidate": plan.sql_candidate,
            },
        )
        yield to_sse("done", {"response_message_id": response_message_id})
        return

    answer = (
        f"{build_demo_answer(user_content)}"
        f" 规划意图：{plan.intent}。"
        f" 候选 SQL：{plan.sql_candidate}。"
        f" 风险等级：{guard.risk_level}。"
    )
    for ch in answer:
        yield to_sse("token", {"delta": ch})
        await asyncio.sleep(0.01)

    yield to_sse(
        "result",
        {
            "response_message_id": response_message_id,
            "summary": "流式输出完成（含 NL2SQL 规划与 SQL Guard 骨架）",
            "intent": plan.intent,
            "table_name": plan.table_name,
            "matched_columns": plan.matched_columns,
            "sql_candidate": plan.sql_candidate,
            "risk_level": guard.risk_level,
        },
    )
    yield to_sse("done", {"response_message_id": response_message_id})
