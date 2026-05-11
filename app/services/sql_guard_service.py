from dataclasses import dataclass


@dataclass
class GuardResult:
    allowed: bool
    risk_level: str
    need_confirmation: bool
    reason: str


def evaluate_sql_risk(sql_text: str, intent: str) -> GuardResult:
    normalized = sql_text.lower().strip()

    # Minimal guard skeleton: block direct full-table update/delete candidates.
    if intent in {"update", "delete"} and " where " not in f" {normalized} ":
        return GuardResult(
            allowed=False,
            risk_level="high",
            need_confirmation=False,
            reason="检测到无 WHERE 的高风险写操作，已拦截。",
        )

    if intent in {"update", "delete"}:
        return GuardResult(
            allowed=True,
            risk_level="high",
            need_confirmation=True,
            reason="写操作需要二次确认后执行。",
        )

    if intent == "insert":
        return GuardResult(
            allowed=True,
            risk_level="medium",
            need_confirmation=False,
            reason="新增操作风险中等，建议参数化执行。",
        )

    return GuardResult(
        allowed=True,
        risk_level="low",
        need_confirmation=False,
        reason="只读查询，允许执行。",
    )
