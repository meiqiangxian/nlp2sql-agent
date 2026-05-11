"""Choose rule-based vs LLM SQL planning; LLM path is optional and always non-fatal."""

from app.core.config import get_settings
from app.services.llm_planner_service import try_llm_sql_plan
from app.services.nl2sql_planner import SqlPlan, build_sql_plan


def resolve_sql_plan(user_text: str) -> tuple[SqlPlan, str]:
    settings = get_settings()
    mode = (settings.planner_mode or "auto").strip().lower()
    if mode not in {"rule", "llm", "auto"}:
        mode = "auto"

    if mode == "rule":
        return build_sql_plan(user_text), "rule"

    llm_url_configured = bool((settings.llm_planning_url or "").strip())
    if mode == "llm":
        if not llm_url_configured:
            return build_sql_plan(user_text), "rule"
        plan = try_llm_sql_plan(user_text)
        return (plan, "llm") if plan else (build_sql_plan(user_text), "rule")

    # auto
    if not llm_url_configured:
        return build_sql_plan(user_text), "rule"
    plan = try_llm_sql_plan(user_text)
    if plan:
        return plan, "llm"
    return build_sql_plan(user_text), "rule"
