"""Tests for state machine."""
import pytest
from daemon.qpp_daemon.state_machine import State, validate_transition, get_next_state_from_heartbeat_loss, is_terminal


def test_disarmed_to_created():
    assert validate_transition(State.DISARMED, State.CREATED) is True


def test_invalid_transition():
    # DISARMED -> EXECUTING_TOOL is invalid
    assert validate_transition(State.DISARMED, State.EXECUTING_TOOL) is False


def test_heartbeat_loss_awaiting_approval():
    assert get_next_state_from_heartbeat_loss(State.AWAITING_APPROVAL) == State.NEEDS_HUMAN


def test_heartbeat_loss_streaming():
    assert get_next_state_from_heartbeat_loss(State.STREAMING) == State.RELAY_WAITING


def test_terminal_states():
    assert is_terminal(State.COMPLETED) is True
    assert is_terminal(State.CANCELED) is True
    assert is_terminal(State.FAILED) is True
    assert is_terminal(State.DISARMED) is True
    assert is_terminal(State.CREATED) is False
