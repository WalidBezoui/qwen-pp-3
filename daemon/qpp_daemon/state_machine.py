"""Explicit authoritative state machine for Qwen-PP runs."""
from __future__ import annotations

from enum import Enum
from typing import Optional


class State(str, Enum):
    DISARMED = "DISARMED"
    CREATED = "CREATED"
    PROMPT_BUILDING = "PROMPT_BUILDING"
    AWAITING_PLAN_APPROVAL = "AWAITING_PLAN_APPROVAL"
    COMPACTING = "COMPACTING"
    OUTBOUND_FIREWALL = "OUTBOUND_FIREWALL"
    AWAITING_USER_SEND = "AWAITING_USER_SEND"
    RELAY_WAITING = "RELAY_WAITING"
    AWAITING_BRAIN = "AWAITING_BRAIN"
    STREAMING = "STREAMING"
    RESPONSE_COMPLETE = "RESPONSE_COMPLETE"
    RESPONSE_UNCERTAIN = "RESPONSE_UNCERTAIN"
    PARSING = "PARSING"
    TOOL_PROPOSED = "TOOL_PROPOSED"
    FINAL_ANSWER = "FINAL_ANSWER"
    POLICY_CHECK = "POLICY_CHECK"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    EXECUTING_TOOL = "EXECUTING_TOOL"
    TOOL_RESULT_READY = "TOOL_RESULT_READY"
    RESUMING = "RESUMING"
    NEEDS_HUMAN = "NEEDS_HUMAN"
    COMPLETED = "COMPLETED"
    CANCELED = "CANCELED"
    FAILED = "FAILED"


TRANSITION_TABLE: dict[tuple[State, State], Optional[str]] = {
    # DISARMED -> CREATED (start run)
    (State.DISARMED, State.CREATED): None,
    # CREATED -> PROMPT_BUILDING / AWAITING_PLAN_APPROVAL
    (State.CREATED, State.PROMPT_BUILDING): None,
    (State.CREATED, State.AWAITING_PLAN_APPROVAL): None,
    # PROMPT_BUILDING -> OUTBOUND_FIREWALL / COMPACTING / RELAY_WAITING / AWAITING_PLAN_APPROVAL
    (State.PROMPT_BUILDING, State.OUTBOUND_FIREWALL): None,
    (State.PROMPT_BUILDING, State.AWAITING_PLAN_APPROVAL): None,
    (State.PROMPT_BUILDING, State.COMPACTING): "compact_safe",
    (State.PROMPT_BUILDING, State.RELAY_WAITING): "heartbeat_lost",
    # AWAITING_PLAN_APPROVAL -> AWAITING_BRAIN / EXECUTING_TOOL / CANCELED
    (State.AWAITING_PLAN_APPROVAL, State.AWAITING_BRAIN): "user_proceed_granted",
    (State.AWAITING_PLAN_APPROVAL, State.EXECUTING_TOOL): "user_proceed_granted",
    (State.AWAITING_PLAN_APPROVAL, State.CANCELED): "user_canceled",
    (State.AWAITING_PLAN_APPROVAL, State.RELAY_WAITING): "heartbeat_lost",
    # COMPACTING -> PROMPT_BUILDING / TOOL_RESULT_READY / RESUMING / RELAY_WAITING
    (State.COMPACTING, State.PROMPT_BUILDING): None,
    (State.COMPACTING, State.RELAY_WAITING): "heartbeat_lost",
    # OUTBOUND_FIREWALL -> AWAITING_USER_SEND / RELAY_WAITING
    (State.OUTBOUND_FIREWALL, State.AWAITING_USER_SEND): None,
    (State.OUTBOUND_FIREWALL, State.RELAY_WAITING): "heartbeat_lost",
    # AWAITING_USER_SEND -> RELAY_WAITING (manual) / AWAITING_BRAIN (auto send enabled - but disabled by default)
    (State.AWAITING_USER_SEND, State.RELAY_WAITING): "heartbeat_lost",
    (State.AWAITING_USER_SEND, State.AWAITING_BRAIN): "user_confirmed",
    # AWAITING_BRAIN -> STREAMING / RELAY_WAITING / RESPONSE_UNCERTAIN / RESPONSE_COMPLETE / NEEDS_HUMAN
    (State.AWAITING_BRAIN, State.STREAMING): "brain_started",
    (State.AWAITING_BRAIN, State.RELAY_WAITING): "heartbeat_lost",
    (State.AWAITING_BRAIN, State.RESPONSE_COMPLETE): "brain_complete",
    (State.AWAITING_BRAIN, State.RESPONSE_UNCERTAIN): "brain_uncertain",
    (State.AWAITING_BRAIN, State.NEEDS_HUMAN): "brain_failed",
    # STREAMING -> RESPONSE_COMPLETE / RESPONSE_UNCERTAIN / RELAY_WAITING / NEEDS_HUMAN
    (State.STREAMING, State.RESPONSE_COMPLETE): "stream_done",
    (State.STREAMING, State.RESPONSE_UNCERTAIN): "stream_uncertain",
    (State.STREAMING, State.RELAY_WAITING): "heartbeat_lost",
    (State.STREAMING, State.NEEDS_HUMAN): "rate_limit_or_login_wall",
    # RESPONSE_COMPLETE -> PARSING / FINAL_ANSWER / NEEDS_HUMAN
    (State.RESPONSE_COMPLETE, State.PARSING): "parse_start",
    (State.RESPONSE_COMPLETE, State.FINAL_ANSWER): "no_tool_call",
    (State.RESPONSE_COMPLETE, State.NEEDS_HUMAN): "parse_failure_max",
    # RESPONSE_UNCERTAIN -> PARSING / NEEDS_HUMAN / RELAY_WAITING
    (State.RESPONSE_UNCERTAIN, State.PARSING): "manual_parse",
    (State.RESPONSE_UNCERTAIN, State.NEEDS_HUMAN): "uncertainty_persistent",
    (State.RESPONSE_UNCERTAIN, State.RELAY_WAITING): "heartbeat_lost",
    # PARSING -> TOOL_PROPOSED / FINAL_ANSWER / NEEDS_HUMAN / RELAY_WAITING
    (State.PARSING, State.TOOL_PROPOSED): "tool_found",
    (State.PARSING, State.FINAL_ANSWER): "final_answer",
    (State.PARSING, State.NEEDS_HUMAN): "parse_failed_strikes",
    (State.PARSING, State.RELAY_WAITING): "heartbeat_lost",
    # TOOL_PROPOSED -> POLICY_CHECK / RELAY_WAITING
    (State.TOOL_PROPOSED, State.POLICY_CHECK): "validate_nonce_and_schema",
    (State.TOOL_PROPOSED, State.RELAY_WAITING): "heartbeat_lost",
    # POLICY_CHECK -> AWAITING_APPROVAL / EXECUTING_TOOL / NEEDS_HUMAN / RELAY_WAITING
    (State.POLICY_CHECK, State.AWAITING_APPROVAL): "approval_required",
    (State.POLICY_CHECK, State.EXECUTING_TOOL): "approved_or_not_required",
    (State.POLICY_CHECK, State.NEEDS_HUMAN): "policy_denied",
    (State.POLICY_CHECK, State.RELAY_WAITING): "heartbeat_lost",
    # AWAITING_APPROVAL -> EXECUTING_TOOL / NEEDS_HUMAN / RELAY_WAITING
    (State.AWAITING_APPROVAL, State.EXECUTING_TOOL): "approval_granted",
    (State.AWAITING_APPROVAL, State.NEEDS_HUMAN): "approval_denied_or_timeout",
    (State.AWAITING_APPROVAL, State.RELAY_WAITING): "heartbeat_lost",
    # EXECUTING_TOOL -> TOOL_RESULT_READY / NEEDS_HUMAN / RELAY_WAITING
    (State.EXECUTING_TOOL, State.TOOL_RESULT_READY): "execution_done",
    (State.EXECUTING_TOOL, State.NEEDS_HUMAN): "execution_failed",
    (State.EXECUTING_TOOL, State.RELAY_WAITING): "heartbeat_lost",
    # TOOL_RESULT_READY -> RESUMING / RELAY_WAITING
    (State.TOOL_RESULT_READY, State.RESUMING): "resume_loop",
    (State.TOOL_RESULT_READY, State.RELAY_WAITING): "heartbeat_lost",
    # RESUMING -> PROMPT_BUILDING / COMPACTING / RELAY_WAITING
    (State.RESUMING, State.PROMPT_BUILDING): "resume_to_prompt",
    (State.RESUMING, State.COMPACTING): "compact_safe_before_prompt",
    (State.RESUMING, State.RELAY_WAITING): "heartbeat_lost",
    # FINAL_ANSWER -> COMPLETED / RELAY_WAITING / NEEDS_HUMAN
    (State.FINAL_ANSWER, State.COMPLETED): "run_done",
    (State.FINAL_ANSWER, State.RELAY_WAITING): "heartbeat_lost",
    (State.FINAL_ANSWER, State.NEEDS_HUMAN): "final_answer_rejected",
    # NEEDS_HUMAN -> RELAY_WAITING / DISARMED / COMPLETED / CANCELED / FAILED
    (State.NEEDS_HUMAN, State.RELAY_WAITING): "manual_continuation_possible",
    (State.NEEDS_HUMAN, State.DISARMED): "terminal_return",
    (State.NEEDS_HUMAN, State.COMPLETED): "human_resolved",
    (State.NEEDS_HUMAN, State.CANCELED): "human_canceled",
    (State.NEEDS_HUMAN, State.FAILED): "human_failed",
    # COMPLETED / CANCELED / FAILED -> DISARMED
    (State.COMPLETED, State.DISARMED): "terminal",
    (State.CANCELED, State.DISARMED): "terminal",
    (State.FAILED, State.DISARMED): "terminal",
    # Heartbeat loss rules
    # AWAITING_APPROVAL + heartbeat lost -> NEEDS_HUMAN (per spec)
    # EXECUTING_TOOL + heartbeat lost -> NEEDS_HUMAN (per spec)
    # COMPACTING must not interrupt STREAMING, EXECUTING_TOOL, AWAITING_APPROVAL
    # COMPACTING only at PROMPT_BUILDING, TOOL_RESULT_READY, RESUMING
}

# Add heartbeat loss special cases
HEARTBEAT_LOSS_MAP: dict[State, State] = {
    State.AWAITING_USER_SEND: State.RELAY_WAITING,
    State.AWAITING_BRAIN: State.RELAY_WAITING,
    State.STREAMING: State.RELAY_WAITING,
    State.RESPONSE_UNCERTAIN: State.RELAY_WAITING,
    State.OUTBOUND_FIREWALL: State.RELAY_WAITING,
    State.COMPACTING: State.RELAY_WAITING,
    State.PARSING: State.RELAY_WAITING,
    State.TOOL_PROPOSED: State.RELAY_WAITING,
    State.POLICY_CHECK: State.RELAY_WAITING,
    State.AWAITING_APPROVAL: State.NEEDS_HUMAN,
    State.EXECUTING_TOOL: State.NEEDS_HUMAN,
    State.RELAY_WAITING: State.RELAY_WAITING,
    State.PROMPT_BUILDING: State.RELAY_WAITING,
    State.TOOL_RESULT_READY: State.RELAY_WAITING,
    State.RESUMING: State.RELAY_WAITING,
    State.FINAL_ANSWER: State.RELAY_WAITING,
}


def validate_transition(from_state: State, to_state: State, reason: Optional[str] = None) -> bool:
    key = (from_state, to_state)
    if key in TRANSITION_TABLE:
        if reason is not None and TRANSITION_TABLE[key] is not None and TRANSITION_TABLE[key] != reason:
            return False
        return True
    # Allow implicit heartbeat loss transitions
    if from_state in HEARTBEAT_LOSS_MAP and to_state == HEARTBEAT_LOSS_MAP[from_state]:
        return True
    return False


def get_next_state_from_heartbeat_loss(current: State) -> State:
    return HEARTBEAT_LOSS_MAP.get(current, State.RELAY_WAITING)


def is_terminal(state: State) -> bool:
    return state in (State.COMPLETED, State.CANCELED, State.FAILED, State.DISARMED)


class StateMachineError(Exception):
    code = "StateMachineError"
    user_message = "Invalid state transition. The run is in an unexpected state."
    recovery_hint = "Check daemon logs and manually transition via dashboard or restart."

    def __init__(self, from_state: State, to_state: State, detail: str = ""):
        self.from_state = from_state
        self.to_state = to_state
        self.detail = detail
        super().__init__(f"Invalid transition from {from_state} to {to_state}: {detail}")
