from dataclasses import dataclass

from app.services.nl2sql_planner import SqlPlan
from app.services.sql_guard_service import GuardResult, evaluate_sql_risk
from app.tools.plan_rewrites import apply_score_intent_select_rewrite
from app.tools.planning_policy import resolve_sql_plan


@dataclass
class PlanningToolResult:
    plan: SqlPlan
    guard: GuardResult
    planner_source: str


def run_planning_tools(user_content: str) -> PlanningToolResult:
    # Keep planning and guard as separate tools so orchestrator can swap
    # implementations (rule-based, LLM-based, policy engine) independently.
    plan, planner_source = resolve_sql_plan(user_content)
    # 成绩/分数问句在规则规划里常被落到单表学生查询，这里纠偏为关联成绩表。
    plan = apply_score_intent_select_rewrite(user_content, plan)
    guard = evaluate_sql_risk(plan.sql_candidate, plan.intent)
    return PlanningToolResult(plan=plan, guard=guard, planner_source=planner_source)
