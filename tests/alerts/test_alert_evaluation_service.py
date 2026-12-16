import pytest
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import Mock

from backend.alerts.alert_evaluation_service import (
    AlertEvaluationService,
)

def _make_service_test_data():
    now = datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc)

    rule = {
        "alert_id": "alert-001",
        "owner_id": "user-001",
        "asset_id": "crypto:BTC",
        "asset_symbol": "BTC",
        "asset_type": "crypto",
        "alert_type": "ONE_TIME",
        "operator": "GTE",
        "threshold": Decimal("50000"),
        "currency": "USD",
        "enabled": True,
        "status": "ACTIVE",
        "condition_met": False,
        "cooldown_seconds": 60,
        "last_triggered_at": None,
        "version": 1,
    }

    quote = {
        "asset_id": "crypto:BTC",
        "symbol": "BTC",
        "asset_type": "crypto",
        "price": Decimal("55000"),
        "currency": "USD",
        "timestamp": now.isoformat(),
    }

    rules_repo = Mock()
    prices_repo = Mock()
    history_repo = Mock()

    rules_repo.get_rule.return_value = rule
    prices_repo.get_price.return_value = quote

    service = AlertEvaluationService(
        rules_repo=rules_repo,
        prices_repo=prices_repo,
        history_repo=history_repo,
    )

    return service, rules_repo, prices_repo, history_repo, rule, quote, now


def test_evaluate_alert_triggers_successfully():
    rules_repo = Mock()
    prices_repo = Mock()
    history_repo = Mock()

    now = datetime.now(timezone.utc)

    rule = {
        "alert_id": "alert-001",
        "owner_id": "user-001",
        "asset_id": "crypto:BTC",
        "asset_symbol": "BTC",
        "asset_type": "crypto",
        "alert_type": "ONE_TIME",
        "operator": "GTE",
        "threshold": Decimal("50000"),
        "currency": "USD",
        "enabled": True,
        "status": "ACTIVE",
        "condition_met": False,
        "cooldown_seconds": 60,
        "last_triggered_at": None,
        "version": 1,
    }

    quote = {
        "asset_id": "crypto:BTC",
        "asset_type": "crypto",
        "price": Decimal("55000"),
        "currency": "USD",
        "timestamp": now.isoformat(),
    }

    updated_rule = {
        **rule,
        "condition_met": True,
        "status": "TRIGGERED",
        "last_evaluated_at": now.isoformat(),
        "last_triggered_at": now.isoformat(),
        "version": 2,
    }
    rules_repo.get_rule.return_value = rule
    prices_repo.get_price.return_value = quote
    rules_repo.transact_trigger.return_value = True

    service = AlertEvaluationService(
        rules_repo=rules_repo,
        prices_repo=prices_repo,
        history_repo=history_repo,
    )

    result = service.evaluate_alert(
        alert_id="alert-001",
        owner_id="user-001",
        now=now,
    )

    assert result["success"] is True
    assert result["eligible"] is True
    assert result["should_trigger"] is True
    assert result["reason"] == "triggered"

    rules_repo.transact_trigger.assert_called_once()
    rules_repo.update_rule.assert_not_called()
    history_repo.create_event.assert_not_called()
def test_evaluate_alert_returns_rule_not_found():
    rules_repo = Mock()
    prices_repo = Mock()
    history_repo = Mock()

    rules_repo.get_rule.return_value = None

    service = AlertEvaluationService(
        rules_repo=rules_repo,
        prices_repo=prices_repo,
        history_repo=history_repo,
    )

    result = service.evaluate_alert(
        alert_id="alert-999",
        owner_id="user-001",
    )

    assert result["success"] is False
    assert result["reason"] == "rule_not_found"

    prices_repo.get_price.assert_not_called()
    history_repo.create_event.assert_not_called()

def test_evaluate_alert_returns_rule_not_found_for_wrong_owner():
    rules_repo = Mock()
    prices_repo = Mock()
    history_repo = Mock()

    rules_repo.get_rule.return_value = {
        "alert_id": "alert-001",
        "owner_id": "user-002",
    }

    service = AlertEvaluationService(
        rules_repo=rules_repo,
        prices_repo=prices_repo,
        history_repo=history_repo,
    )

    result = service.evaluate_alert(
        alert_id="alert-001",
        owner_id="user-001",
    )

    assert result["success"] is False
    assert result["reason"] == "rule_not_found"

    prices_repo.get_price.assert_not_called()
    history_repo.create_event.assert_not_called()
    rules_repo.update_rule.assert_not_called()

def test_evaluate_alert_returns_quote_not_found():
    rules_repo = Mock()
    prices_repo = Mock()
    history_repo = Mock()

    rule = {
        "alert_id": "alert-001",
        "owner_id": "user-001",
        "asset_id": "crypto:BTC",
        "version": 1,
    }

    rules_repo.get_rule.return_value = rule
    prices_repo.get_price.return_value = None

    service = AlertEvaluationService(
        rules_repo=rules_repo,
        prices_repo=prices_repo,
        history_repo=history_repo,
    )

    result = service.evaluate_alert(
        alert_id="alert-001",
        owner_id="user-001",
    )

    assert result["success"] is False
    assert result["reason"] == "quote_not_found"

    rules_repo.update_rule.assert_not_called()
    history_repo.create_event.assert_not_called()

def test_evaluate_alert_rejects_invalid_quote_type():
    rules_repo = Mock()
    prices_repo = Mock()
    history_repo = Mock()

    rule = {
        "alert_id": "alert-001",
        "owner_id": "user-001",
        "asset_id": "crypto:BTC",
        "version": 1,
    }

    rules_repo.get_rule.return_value = rule
    prices_repo.get_price.return_value = "55000"

    service = AlertEvaluationService(
        rules_repo=rules_repo,
        prices_repo=prices_repo,
        history_repo=history_repo,
    )

    with pytest.raises(ValueError, match="Invalid quote returned by repository"):
        service.evaluate_alert(
            alert_id="alert-001",
            owner_id="user-001",
        )

    rules_repo.update_rule.assert_not_called()
    history_repo.create_event.assert_not_called()

def test_evaluate_alert_rejects_quote_missing_required_field():
    rules_repo = Mock()
    prices_repo = Mock()
    history_repo = Mock()

    rule = {
        "alert_id": "alert-001",
        "owner_id": "user-001",
        "asset_id": "crypto:BTC",
        "version": 1,
    }

    quote = {
        "asset_id": "crypto:BTC",
        "asset_type": "crypto",
        "price": Decimal("55000"),
        "currency": "USD",
        # Missing timestamp
    }

    rules_repo.get_rule.return_value = rule
    prices_repo.get_price.return_value = quote

    service = AlertEvaluationService(
        rules_repo=rules_repo,
        prices_repo=prices_repo,
        history_repo=history_repo,
    )

    with pytest.raises(
        ValueError,
        match="Missing quote fields",
    ):
        service.evaluate_alert(
            alert_id="alert-001",
            owner_id="user-001",
        )

    rules_repo.update_rule.assert_not_called()
    history_repo.create_event.assert_not_called()

def test_evaluate_alert_rejects_quote_asset_id_mismatch():
    rules_repo = Mock()
    prices_repo = Mock()
    history_repo = Mock()

    rule = {
        "alert_id": "alert-001",
        "owner_id": "user-001",
        "asset_id": "crypto:BTC",
        "version": 1,
    }

    quote = {
        "asset_id": "crypto:ETH",
        "asset_type": "crypto",
        "price": Decimal("3000"),
        "currency": "USD",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    rules_repo.get_rule.return_value = rule
    prices_repo.get_price.return_value = quote

    service = AlertEvaluationService(
        rules_repo=rules_repo,
        prices_repo=prices_repo,
        history_repo=history_repo,
    )

    with pytest.raises(
        ValueError,
        match="Quote asset_id mismatch",
    ):
        service.evaluate_alert(
            alert_id="alert-001",
            owner_id="user-001",
        )

    rules_repo.update_rule.assert_not_called()
    history_repo.create_event.assert_not_called()

def test_evaluate_alert_rejects_invalid_alert_id():
    service, rules_repo, _, _, _, _, _ = _make_service_test_data()

    with pytest.raises(ValueError, match="Invalid alert_id"):
        service.evaluate_alert(
            alert_id=" ",
            owner_id="user-001",
        )

    rules_repo.get_rule.assert_not_called()

def test_evaluate_alert_rejects_invalid_owner_id():
    service, rules_repo, _, _, _, _, _ = _make_service_test_data()

    with pytest.raises(ValueError, match="Invalid owner_id"):
        service.evaluate_alert(
            alert_id="alert-001",
            owner_id="",
        )

    rules_repo.get_rule.assert_not_called()

def test_evaluate_alert_rejects_invalid_rule_type():
    service, rules_repo, _, _, _, _, _ = _make_service_test_data()

    rules_repo.get_rule.return_value = "invalid-rule"

    with pytest.raises(
        ValueError,
        match="Invalid rule returned by repository",
    ):
        service.evaluate_alert(
            alert_id="alert-001",
            owner_id="user-001",
        )

def test_evaluate_alert_does_not_trigger_when_condition_is_false():
    service, rules_repo, prices_repo, history_repo, rule, quote, now = (
        _make_service_test_data()
    )

    quote["price"] = Decimal("45000")

    updated_rule = {
        **rule,
        "last_evaluated_at": now.isoformat(),
        "version": 2,
    }

    rules_repo.update_rule.return_value = updated_rule

    result = service.evaluate_alert(
        alert_id="alert-001",
        owner_id="user-001",
        now=now,
    )

    assert result["success"] is True
    assert result["eligible"] is True
    assert result["should_trigger"] is False

    rules_repo.update_rule.assert_called_once()
    history_repo.create_event.assert_not_called()

def test_evaluate_alert_returns_concurrent_update():
    service, rules_repo, _, history_repo, _, _, now = (
        _make_service_test_data()
    )

    rules_repo.transact_trigger.return_value = False

    result = service.evaluate_alert(
        alert_id="alert-001",
        owner_id="user-001",
        now=now,
    )

    assert result["success"] is False
    assert result["reason"] == (
        "concurrent_update_or_transaction_failed"
    )

    rules_repo.transact_trigger.assert_called_once()
    rules_repo.update_rule.assert_not_called()
    history_repo.create_event.assert_not_called()

def test_evaluate_alert_returns_error_when_transaction_fails():
    service, rules_repo, _, history_repo, rule, _, now = (
        _make_service_test_data()
    )

    updated_rule = {
        **rule,
        "condition_met": True,
        "status": "TRIGGERED",
        "last_evaluated_at": now.isoformat(),
        "last_triggered_at": now.isoformat(),
        "version": 2,
    }

    rules_repo.transact_trigger.return_value = False

    result = service.evaluate_alert(
        alert_id="alert-001",
        owner_id="user-001",
        now=now,
    )

    assert result["success"] is False
    assert result["reason"] == (
    "concurrent_update_or_transaction_failed"
)       
    rules_repo.transact_trigger.assert_called_once()
    rules_repo.update_rule.assert_not_called()
    history_repo.create_event.assert_not_called()

def test_evaluate_alert_creates_correct_history_event():
    service, rules_repo, _, history_repo, rule, quote, now = (
        _make_service_test_data()
    )

    updated_rule = {
        **rule,
        "condition_met": True,
        "status": "TRIGGERED",
        "last_evaluated_at": now.isoformat(),
        "last_triggered_at": now.isoformat(),
        "version": 2,
    }

    rules_repo.transact_trigger.return_value = True

    result = service.evaluate_alert(
        alert_id="alert-001",
        owner_id="user-001",
        now=now,
    )

    assert result["success"] is True
    assert result["should_trigger"] is True

    history_repo.create_event.assert_not_called()
    rules_repo.transact_trigger.assert_called_once()

    event = rules_repo.transact_trigger.call_args.kwargs["event"]

    assert event["alert_id"] == "alert-001"
    assert event["owner_id"] == "user-001"
    assert event["asset_id"] == "crypto:BTC"
    assert event["price"] == quote["price"]
    assert event["threshold"] == rule["threshold"]
    assert event["notification_status"] == "PENDING"
    assert event["event_id"]
def test_evaluate_alert_skips_stale_quote():
    service, rules_repo, prices_repo, history_repo, _, quote, now = (
        _make_service_test_data()
    )

    quote["timestamp"] = (
        now.replace(year=2025).isoformat()
    )

    result = service.evaluate_alert(
        alert_id="alert-001",
        owner_id="user-001",
        now=now,
    )

    assert result["success"] is True
    assert result["eligible"] is False
    assert result["should_trigger"] is False

    rules_repo.update_rule.assert_not_called()
    history_repo.create_event.assert_not_called()

def test_evaluate_alert_requests_correct_asset_id():
    service, rules_repo, prices_repo, _, _, _, now = (
        _make_service_test_data()
    )

    rules_repo.update_rule.return_value = {
        "alert_id": "alert-001",
        "owner_id": "user-001",
        "version": 2,
    }

    service.evaluate_alert(
        alert_id="alert-001",
        owner_id="user-001",
        now=now,
    )

    prices_repo.get_price.assert_called_once_with("crypto:BTC")

def test_evaluate_alert_updates_rule_with_expected_version():
    service, rules_repo, _, _, rule, _, now = (
        _make_service_test_data()
    )

    rules_repo.transact_trigger.return_value = True

    service.evaluate_alert(
        alert_id="alert-001",
        owner_id="user-001",
        now=now,
    )

    rules_repo.transact_trigger.assert_called_once()

    kwargs = rules_repo.transact_trigger.call_args.kwargs

    assert kwargs["alert_id"] == "alert-001"
    assert kwargs["owner_id"] == "user-001"
    assert kwargs["expected_version"] == rule["version"]
    assert kwargs["updates"]["condition_met"] is True

    rules_repo.update_rule.assert_not_called()

def test_evaluate_alert_rejects_asset_type_mismatch():
    service, rules_repo, _, history_repo, _, quote, now = (
        _make_service_test_data()
    )

    quote["asset_type"] = "stock"

    result = service.evaluate_alert(
        alert_id="alert-001",
        owner_id="user-001",
        now=now,
    )

    assert result["success"] is True
    assert result["eligible"] is False
    assert result["should_trigger"] is False

    rules_repo.update_rule.assert_not_called()
    history_repo.create_event.assert_not_called()

def test_evaluate_alert_rejects_currency_mismatch():
    service, rules_repo, _, history_repo, _, quote, now = (
        _make_service_test_data()
    )

    quote["currency"] = "EUR"

    result = service.evaluate_alert(
        alert_id="alert-001",
        owner_id="user-001",
        now=now,
    )

    assert result["success"] is True
    assert result["eligible"] is False
    assert result["should_trigger"] is False

    rules_repo.update_rule.assert_not_called()
    history_repo.create_event.assert_not_called()

def test_evaluate_alert_skips_stock_when_market_is_closed():
    service, rules_repo, prices_repo, history_repo, rule, quote, now = (
        _make_service_test_data()
    )

    rule["asset_id"] = "stock:AAPL"
    rule["asset_symbol"] = "AAPL"
    rule["asset_type"] = "stock"

    quote["asset_id"] = "stock:AAPL"
    quote["symbol"] = "AAPL"
    quote["asset_type"] = "stock"

    prices_repo.get_price.return_value = quote
    rules_repo.get_rule.return_value = rule

    result = service.evaluate_alert(
        alert_id="alert-001",
        owner_id="user-001",
        market_is_open=False,
        now=now,
    )

    assert result["success"] is True
    assert result["eligible"] is False
    assert result["should_trigger"] is False

    rules_repo.update_rule.assert_not_called()
    history_repo.create_event.assert_not_called()

def test_evaluate_alert_rejects_non_string_alert_id():
    service, rules_repo, _, _, _, _, _ = (
        _make_service_test_data()
    )

    with pytest.raises(ValueError, match="Invalid alert_id"):
        service.evaluate_alert(
            alert_id=None,
            owner_id="user-001",
        )

    rules_repo.get_rule.assert_not_called()