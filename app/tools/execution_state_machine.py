from dataclasses import dataclass


@dataclass
class ExecutionPhase:
    phase: str
    need_confirmation: bool
    can_execute: bool
    status_message: str


def resolve_execution_phase(*, allowed: bool, need_confirmation: bool, confirmed: bool) -> ExecutionPhase:
    # Two-phase design: high-risk writes are planned first and only executed
    # after an explicit confirmation signal.
    if not allowed:
        return ExecutionPhase(
            phase="blocked",
            need_confirmation=False,
            can_execute=False,
            status_message="风险策略拦截，本次不允许执行。",
        )
    if need_confirmation and not confirmed:
        return ExecutionPhase(
            phase="confirm_required",
            need_confirmation=True,
            can_execute=False,
            status_message="高风险操作等待用户确认。",
        )
    return ExecutionPhase(
        phase="execute",
        need_confirmation=False,
        can_execute=True,
        status_message="已通过校验，进入执行阶段。",
    )
