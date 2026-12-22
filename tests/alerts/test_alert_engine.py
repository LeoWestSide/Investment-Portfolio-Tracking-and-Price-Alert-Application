
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from backend.alerts.alert_engine import AlertEngine


@pytest.fixture
def valid_rule():
    return {
        "alert_id": "alert-001",
        "asset_id": "crypto:BTC",
        "asset_type": "crypto",
        "alert_type": "ONE_TIME",
        "operator": "GT",
        "threshold": Decimal("100000"),
        "currency": "USD",
        "enabled": True,
        "status": "ACTIVE",
    }


@pytest.fixture
def valid_quote():
    return {
        "asset_id": "crypto:BTC",
        "asset_type": "crypto",
        "price": Decimal("101000"),
        "currency": "USD",
        "timestamp": "2026-12-15T10:00:00+00:00",
    }


@pytest.fixture
def fixed_now():
    return datetime(2026, 12, 15, 10, 1, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    "price, operator, threshold, expected",
    [
        ("101", "GT", "100", True),
        ("100", "GT", "100", False),
        ("100", "GTE", "100", True),
        ("99", "GTE", "100", False),
        ("99", "LT", "100", True),
        ("100", "LT", "100", False),
        ("100", "LTE", "100", True),
        ("101", "LTE", "100", False),
    ],
)
def test_evaluate_condition(
    price, operator, threshold, expected
):
    result = AlertEngine.evaluate_condition(
        price=price,
        threshold=threshold,
        operator=operator,
    )

    assert result is expected


def test_evaluate_rule_triggers_false_to_true(
    valid_rule, valid_quote, fixed_now
):
    result = AlertEngine.evaluate_rule(
        valid_rule,
        valid_quote,
        previous_condition_met=False,
        now=fixed_now,
    )

    assert result["eligible"] is True
    assert result["current_condition"] is True
    assert result["trigger_edge"] is True


def test_evaluate_rule_does_not_trigger_when_already_true(
    valid_rule, valid_quote, fixed_now
):
    result = AlertEngine.evaluate_rule(
        valid_rule,
        valid_quote,
        previous_condition_met=True,
        now=fixed_now,
    )

    assert result["eligible"] is True
    assert result["current_condition"] is True
    assert result["trigger_edge"] is False


def test_evaluate_rule_does_not_trigger_when_condition_false(
    valid_rule, valid_quote, fixed_now
):
    valid_quote["price"] = Decimal("99000")

    result = AlertEngine.evaluate_rule(
        valid_rule,
        valid_quote,
        previous_condition_met=False,
        now=fixed_now,
    )

    assert result["eligible"] is True
    assert result["current_condition"] is False
    assert result["trigger_edge"] is False


def test_evaluate_rule_rejects_asset_mismatch(
    valid_rule, valid_quote, fixed_now
):
    valid_quote["asset_id"] = "crypto:ETH"

    result = AlertEngine.evaluate_rule(
        valid_rule,
        valid_quote,
        now=fixed_now,
    )

    assert result["eligible"] is False
    assert result["reason"] == "asset_mismatch"


def test_evaluate_rule_rejects_asset_type_mismatch(
    valid_rule, valid_quote, fixed_now
):
    valid_quote["asset_type"] = "stock"

    result = AlertEngine.evaluate_rule(
        valid_rule,
        valid_quote,
        now=fixed_now,
    )

    assert result["eligible"] is False
    assert result["reason"] == "asset_type_mismatch"


def test_evaluate_rule_rejects_currency_mismatch(
    valid_rule, valid_quote, fixed_now
):
    valid_quote["currency"] = "EUR"

    result = AlertEngine.evaluate_rule(
        valid_rule,
        valid_quote,
        now=fixed_now,
    )

    assert result["eligible"] is False
    assert result["reason"] == "currency_mismatch"


def test_evaluate_rule_rejects_stale_quote(
    valid_rule, valid_quote, fixed_now
):
    valid_quote["timestamp"] = "2026-12-15T09:50:00+00:00"

    result = AlertEngine.evaluate_rule(
        valid_rule,
        valid_quote,
        now=fixed_now,
    )

    assert result["eligible"] is False
    assert result["reason"] == "stale"


def test_evaluate_rule_rejects_stale_latest_prices_fetch_record(
    valid_rule, valid_quote, fixed_now
):
    valid_quote["fetched_at"] = "2026-12-15T09:50:00+00:00"

    result = AlertEngine.evaluate_rule(
        valid_rule,
        valid_quote,
        now=fixed_now,
    )

    assert result["eligible"] is False
    assert result["reason"] == "stale"


def test_evaluate_rule_rejects_future_timestamp(
    valid_rule, valid_quote, fixed_now
):
    valid_quote["timestamp"] = "2026-12-15T10:02:00+00:00"

    with pytest.raises(ValueError):
        AlertEngine.evaluate_rule(
            valid_rule,
            valid_quote,
            now=fixed_now,
        )


def test_evaluate_rule_rejects_invalid_price(
    valid_rule, valid_quote, fixed_now
):
    valid_quote["price"] = Decimal("NaN")

    with pytest.raises(ValueError):
        AlertEngine.evaluate_rule(
            valid_rule,
            valid_quote,
            now=fixed_now,
        )


def test_evaluate_rule_rejects_invalid_threshold(
    valid_rule, valid_quote, fixed_now
):
    valid_rule["threshold"] = Decimal("-100")

    with pytest.raises(ValueError):
        AlertEngine.evaluate_rule(
            valid_rule,
            valid_quote,
            now=fixed_now,
        )


def test_evaluate_rule_rejects_invalid_previous_state(
    valid_rule, valid_quote, fixed_now
):
    with pytest.raises(ValueError):
        AlertEngine.evaluate_rule(
            valid_rule,
            valid_quote,
            previous_condition_met="false",
            now=fixed_now,
        )


def test_evaluate_rule_rejects_invalid_operator(
    valid_rule, valid_quote, fixed_now
):
    valid_rule["operator"] = "EQ"

    with pytest.raises(ValueError):
        AlertEngine.evaluate_rule(
            valid_rule,
            valid_quote,
            now=fixed_now,
        )


def test_evaluate_rule_rejects_invalid_alert_type(
    valid_rule, valid_quote, fixed_now
):
    valid_rule["alert_type"] = "REPEATED"

    with pytest.raises(ValueError):
        AlertEngine.evaluate_rule(
            valid_rule,
            valid_quote,
            now=fixed_now,
        )


def test_evaluate_rule_rejects_missing_quote_fields(
    valid_rule, valid_quote, fixed_now
):
    del valid_quote["timestamp"]

    result = AlertEngine.evaluate_rule(
        valid_rule,
        valid_quote,
        now=fixed_now,
    )

    assert result["eligible"] is False
    assert result["reason"] == "missing_quote_fields"


def test_evaluate_rule_rejects_missing_rule_fields(
    valid_rule, valid_quote, fixed_now
):
    del valid_rule["threshold"]

    with pytest.raises(ValueError):
        AlertEngine.evaluate_rule(
            valid_rule,
            valid_quote,
            now=fixed_now,
        )

@pytest.mark.parametrize(
    "status",
    ["DISABLED", "DELETED", "TRIGGERED", "ERROR"],
)
def test_evaluate_rule_rejects_inactive_status(
    valid_rule, valid_quote, fixed_now, status
):
    valid_rule["status"] = status

    result = AlertEngine.evaluate_rule(
        valid_rule,
        valid_quote,
        now=fixed_now,
    )

    assert result["eligible"] is False
    assert result["reason"] == "rule_not_active"
    assert result["trigger_edge"] is False

def test_evaluate_rule_rejects_disabled_rule(
    valid_rule, valid_quote, fixed_now
):
    valid_rule["enabled"] = False

    result = AlertEngine.evaluate_rule(
        valid_rule,
        valid_quote,
        now=fixed_now,
    )

    assert result["eligible"] is False
    assert result["reason"] == "rule_disabled"
    assert result["trigger_edge"] is False

def test_evaluate_rule_rejects_disabled_rule(
    valid_rule, valid_quote, fixed_now
):
    valid_rule["enabled"] = False

    result = AlertEngine.evaluate_rule(
        valid_rule,
        valid_quote,
        now=fixed_now,
    )

    assert result["eligible"] is False
    assert result["reason"] == "rule_disabled"
    assert result["trigger_edge"] is False

@pytest.mark.parametrize(
    "enabled",
    ["True", "False", 1, 0, None],
)
def test_evaluate_rule_rejects_invalid_enabled_type(
    valid_rule, valid_quote, fixed_now, enabled
):
    valid_rule["enabled"] = enabled

    with pytest.raises(ValueError):
        AlertEngine.evaluate_rule(
            valid_rule,
            valid_quote,
            now=fixed_now,
        )

@pytest.mark.parametrize(
    "status",
    [123, None, "UNKNOWN", ""],
)
def test_evaluate_rule_rejects_invalid_status(
    valid_rule, valid_quote, fixed_now, status
):
    valid_rule["status"] = status

    with pytest.raises(ValueError):
        AlertEngine.evaluate_rule(
            valid_rule,
            valid_quote,
            now=fixed_now,
        )
