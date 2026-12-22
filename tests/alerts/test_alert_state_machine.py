
from datetime import datetime, timedelta, timezone

import pytest

from backend.alerts.alert_state_machine import AlertStateMachine


@pytest.fixture
def now():
    return datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)


@pytest.fixture
def repeating_rule():
    return {
        "alert_id": "alert-001",
        "alert_type": "REPEATING",
        "status": "ACTIVE",
        "enabled": True,
        "condition_met": False,
        "cooldown_seconds": 60,
        "last_triggered_at": None,
    }


@pytest.fixture
def one_time_rule():
    return {
        "alert_id": "alert-002",
        "alert_type": "ONE_TIME",
        "status": "ACTIVE",
        "enabled": True,
        "condition_met": False,
        "cooldown_seconds": 0,
        "last_triggered_at": None,
    }


def test_repeating_rule_triggers_on_false_to_true(
    repeating_rule, now
):
    result = AlertStateMachine.transition(
        repeating_rule,
        True,
        now,
    )

    assert result["should_trigger"] is True
    assert result["reason"] == "triggered"
    assert result["updates"]["condition_met"] is True
    assert result["updates"]["last_triggered_at"] == now.isoformat()


def test_repeating_rule_does_not_trigger_when_condition_unchanged(
    repeating_rule, now
):
    repeating_rule["condition_met"] = True

    result = AlertStateMachine.transition(
        repeating_rule,
        True,
        now,
    )

    assert result["should_trigger"] is False
    assert result["reason"] == "condition_unchanged"


def test_repeating_rule_rearms_when_condition_becomes_false(
    repeating_rule, now
):
    repeating_rule["condition_met"] = True

    result = AlertStateMachine.transition(
        repeating_rule,
        False,
        now,
    )

    assert result["should_trigger"] is False
    assert result["updates"]["condition_met"] is False


def test_repeating_rule_triggers_again_after_cooldown(
    repeating_rule, now
):
    repeating_rule["last_triggered_at"] = (
        now - timedelta(seconds=61)
    )

    result = AlertStateMachine.transition(
        repeating_rule,
        True,
        now,
    )

    assert result["should_trigger"] is True
    assert result["reason"] == "triggered"


def test_repeating_rule_rejects_trigger_during_cooldown(
    repeating_rule, now
):
    repeating_rule["last_triggered_at"] = (
        now - timedelta(seconds=30)
    )

    result = AlertStateMachine.transition(
        repeating_rule,
        True,
        now,
    )

    assert result["should_trigger"] is False
    assert result["reason"] == "cooldown_active"


def test_one_time_rule_transitions_to_triggered(
    one_time_rule, now
):
    result = AlertStateMachine.transition(
        one_time_rule,
        True,
        now,
    )

    assert result["should_trigger"] is True
    assert result["updates"]["status"] == "TRIGGERED"
    assert result["updates"]["enabled"] is False
    assert result["updates"]["last_triggered_at"] == now.isoformat()


def test_one_time_rule_does_not_trigger_again(
    one_time_rule, now
):
    one_time_rule["status"] = "TRIGGERED"
    one_time_rule["condition_met"] = False

    result = AlertStateMachine.transition(
        one_time_rule,
        True,
        now,
    )

    assert result["should_trigger"] is False
    assert result["reason"] == "rule_not_active"


def test_disabled_rule_does_not_trigger(
    repeating_rule, now
):
    repeating_rule["enabled"] = False

    result = AlertStateMachine.transition(
        repeating_rule,
        True,
        now,
    )

    assert result["should_trigger"] is False
    assert result["reason"] == "rule_disabled"


def test_invalid_current_condition_raises_value_error(
    repeating_rule, now
):
    with pytest.raises(ValueError):
        AlertStateMachine.transition(
            repeating_rule,
            "True",
            now,
        )


def test_invalid_cooldown_raises_value_error(
    repeating_rule, now
):
    repeating_rule["cooldown_seconds"] = -1

    with pytest.raises(ValueError):
        AlertStateMachine.transition(
            repeating_rule,
            True,
            now,
        )

def test_repeating_rule_can_trigger_again_with_zero_cooldown(
    repeating_rule, now
):
    repeating_rule["cooldown_seconds"] = 0
    repeating_rule["last_triggered_at"] = now
    repeating_rule["condition_met"] = True

    result = AlertStateMachine.transition(
        rule=repeating_rule,
        current_condition=True,
        now=now,
    )

    # Phải có false -> true edge mới.
    assert result["should_trigger"] is False


def test_repeating_rule_triggers_after_new_edge_with_zero_cooldown(
    repeating_rule, now
):
    repeating_rule["cooldown_seconds"] = 0
    repeating_rule["last_triggered_at"] = now
    repeating_rule["condition_met"] = False

    result = AlertStateMachine.transition(
        rule=repeating_rule,
        current_condition=True,
        now=now,
    )

    assert result["should_trigger"] is True
    assert result["reason"] == "triggered"


def test_transition_accepts_different_aware_timezones(
    repeating_rule, now
):
    from datetime import timedelta, timezone

    another_timezone = timezone(timedelta(hours=7))
    local_now = now.astimezone(another_timezone)

    result = AlertStateMachine.transition(
        rule=repeating_rule,
        current_condition=True,
        now=local_now,
    )

    assert result["should_trigger"] is True


def test_transition_rejects_invalid_alert_type(
    repeating_rule, now
):
    repeating_rule["alert_type"] = []

    with pytest.raises(ValueError):
        AlertStateMachine.transition(
            rule=repeating_rule,
            current_condition=True,
            now=now,
        )

def test_repeating_rule_accepts_iso_timestamp(repeating_rule, now):
    repeating_rule["last_triggered_at"] = (
        now.isoformat()
    )

    result = AlertStateMachine.transition(
        rule=repeating_rule,
        current_condition=True,
        now=now,
    )

    assert result["should_trigger"] is True


def test_repeating_rule_respects_cooldown_with_iso_timestamp(
    repeating_rule, now
):
    from datetime import timedelta

    last_triggered = now - timedelta(seconds=30)

    repeating_rule["last_triggered_at"] = (
        last_triggered.isoformat()
    )

    result = AlertStateMachine.transition(
        rule=repeating_rule,
        current_condition=True,
        now=now,
    )

    assert result["should_trigger"] is False
    assert result["reason"] == "cooldown_active"


def test_repeating_rule_accepts_iso_timestamp(repeating_rule, now):
    from datetime import timedelta

    last_triggered = now - timedelta(seconds=61)

    repeating_rule["last_triggered_at"] = (
        last_triggered.isoformat()
    )

    result = AlertStateMachine.transition(
        rule=repeating_rule,
        current_condition=True,
        now=now,
    )

    assert result["should_trigger"] is True

def test_repeating_rule_rejects_invalid_iso_timestamp(
    repeating_rule, now
):
    repeating_rule["last_triggered_at"] = "invalid-timestamp"

    with pytest.raises(ValueError):
        AlertStateMachine.transition(
            rule=repeating_rule,
            current_condition=True,
            now=now,
        )

def test_repeating_rule_rejects_future_last_triggered_at(
    repeating_rule, now
):
    from datetime import timedelta

    repeating_rule["last_triggered_at"] = (
        now + timedelta(seconds=60)
    )

    with pytest.raises(ValueError):
        AlertStateMachine.transition(
            rule=repeating_rule,
            current_condition=True,
            now=now,
        )
