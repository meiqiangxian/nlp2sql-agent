"""可选 LLM 规划服务：优先支持 OpenAI 兼容接口（含 Qwen），失败时返回 None。"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path

from app.core.config import get_settings
from app.services.nl2sql_planner import SqlPlan
from app.services.schema_service import build_schema_digest


def _load_few_shot_examples() -> list[dict]:
    path = Path(__file__).resolve().parents[1] / "config" / "llm_few_shot_examples.json"
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    return payload if isinstance(payload, list) else []


def _parse_plan_payload(data: object) -> SqlPlan | None:
    if not isinstance(data, dict):
        return None
    required = ("intent", "sql_candidate", "risk_level", "reasoning_summary", "table_name")
    if not all(k in data for k in required):
        return None
    matched = data.get("matched_columns", [])
    if not isinstance(matched, list):
        matched = []
    return SqlPlan(
        intent=str(data["intent"]),
        sql_candidate=str(data["sql_candidate"]),
        risk_level=str(data["risk_level"]),
        reasoning_summary=str(data["reasoning_summary"]),
        table_name=str(data["table_name"]),
        matched_columns=[str(x) for x in matched],
    )


def _strip_json_fence(text_content: str) -> str:
    """处理模型返回被 ```json 包裹的情况。"""
    content = text_content.strip()
    if content.startswith("```"):
        content = content.strip("`")
        if content.startswith("json"):
            content = content[4:].strip()
    return content


def _build_openai_compatible_body(user_text: str) -> dict:
    """构造 OpenAI 兼容请求体，Qwen 兼容模式可直接复用。"""
    schema_digest = build_schema_digest()
    few_shot = _load_few_shot_examples()
    examples_text = json.dumps(few_shot, ensure_ascii=False)
    system_prompt = (
        "你是 SQL 规划助手。请输出 JSON 对象，字段必须包含："
        "intent, sql_candidate, risk_level, reasoning_summary, table_name, matched_columns。"
        "不要输出除 JSON 以外的内容。"
    )
    user_prompt = (
        f"用户请求：{user_text}\n"
        f"Schema 摘要：\n{schema_digest}\n"
        f"Few-shot：{examples_text}\n"
        "请根据请求返回规划 JSON。"
    )
    settings = get_settings()
    return {
        "model": settings.llm_planning_model or "qwen-max",
        "temperature": 0,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }


def _build_custom_body(user_text: str) -> dict:
    """保留历史自定义规划接口兼容。"""
    settings = get_settings()
    return {
        "user_query": user_text,
        "schema_digest": build_schema_digest(),
        "few_shot": _load_few_shot_examples(),
        "model": settings.llm_planning_model or "default",
    }


def _parse_llm_response(payload: object) -> SqlPlan | None:
    """兼容三类响应：直出 plan、{plan:...}、OpenAI choices 文本。"""
    if isinstance(payload, dict) and "plan" in payload:
        return _parse_plan_payload(payload["plan"])
    plan = _parse_plan_payload(payload)
    if plan:
        return plan
    if isinstance(payload, dict) and isinstance(payload.get("choices"), list) and payload["choices"]:
        first = payload["choices"][0]
        if isinstance(first, dict):
            message = first.get("message", {})
            if isinstance(message, dict):
                content = message.get("content", "")
                if isinstance(content, str) and content.strip():
                    try:
                        json_obj = json.loads(_strip_json_fence(content))
                    except json.JSONDecodeError:
                        return None
                    return _parse_plan_payload(json_obj)
    return None


def try_llm_sql_plan(user_text: str) -> SqlPlan | None:
    """调用外部 LLM 规划接口；不可用时返回 None 触发规则回退。"""
    settings = get_settings()
    url = (settings.llm_planning_url or "").strip()
    if not url:
        return None

    # 约定：URL 包含 /chat/completions 时走 OpenAI 兼容请求格式（Qwen 可直接用）。
    if "/chat/completions" in url:
        body = _build_openai_compatible_body(user_text)
    else:
        body = _build_custom_body(user_text)
    raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=raw,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    api_key = (settings.llm_planning_api_key or "").strip()
    if api_key:
        request.add_header("Authorization", f"Bearer {api_key}")

    try:
        with urllib.request.urlopen(request, timeout=settings.llm_planning_timeout_seconds) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError, OSError):
        return None

    return _parse_llm_response(payload)
