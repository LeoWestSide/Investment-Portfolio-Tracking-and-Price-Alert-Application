
from unittest.mock import Mock

import pytest

from backend.alerts.alert_history_repo import AlertHistoryRepository


@pytest.fixture
def table():
    return Mock()


@pytest.fixture
def repo(table):
    return AlertHistoryRepository(table)


@pytest.fixture
def valid_event():
    return {
        "alert_id": "alert-001",
        "event_id": "event-001",
        "owner_id": "user-001",
        "asset_id": "crypto:BTC",
        "asset_symbol": "BTC",
        "operator": "GTE",
        "price": "100000",
        "threshold": "95000",
        "currency": "USD",
        "triggered_at": "2026-12-16T01:00:00+00:00",
        "notification_status": "PENDING",
    }


def test_create_event_success(repo, table, valid_event):
    table.put_item.return_value = {}

    result = repo.create_event(valid_event)

    assert result is True
    table.put_item.assert_called_once()

    saved_event = table.put_item.call_args.kwargs["Item"]
    assert saved_event["price"] == 100000
    assert saved_event["threshold"] == 95000


def test_create_event_rejects_non_dict(repo):
    with pytest.raises(ValueError):
        repo.create_event(None)


@pytest.mark.parametrize(
    "field",
    [
        "alert_id",
        "event_id",
        "owner_id",
        "asset_id",
        "asset_symbol",
        "operator",
        "price",
        "threshold",
        "currency",
        "triggered_at",
        "notification_status",
    ],
)
def test_create_event_rejects_missing_required_field(
    repo, valid_event, field
):
    event = dict(valid_event)
    del event[field]

    with pytest.raises(ValueError):
        repo.create_event(event)


@pytest.mark.parametrize(
    "value",
    ["", "   ", None, 123],
)
def test_create_event_rejects_invalid_alert_id(
    repo, valid_event, value
):
    valid_event["alert_id"] = value

    with pytest.raises(ValueError):
        repo.create_event(valid_event)


@pytest.mark.parametrize(
    "operator",
    ["INVALID", "", None],
)
def test_create_event_rejects_invalid_operator(
    repo, valid_event, operator
):
    valid_event["operator"] = operator

    with pytest.raises(ValueError):
        repo.create_event(valid_event)


@pytest.mark.parametrize(
    "status",
    ["UNKNOWN", "", None],
)
def test_create_event_rejects_invalid_notification_status(
    repo, valid_event, status
):
    valid_event["notification_status"] = status

    with pytest.raises(ValueError):
        repo.create_event(valid_event)


@pytest.mark.parametrize(
    "price",
    ["0", "-1", "NaN", "Infinity", "invalid"],
)
def test_create_event_rejects_invalid_price(
    repo, valid_event, price
):
    valid_event["price"] = price

    with pytest.raises(ValueError):
        repo.create_event(valid_event)


@pytest.mark.parametrize(
    "timestamp",
    [
        "invalid",
        "2026-12-16T01:00:00",
        None,
    ],
)
def test_create_event_rejects_invalid_timestamp(
    repo, valid_event, timestamp
):
    valid_event["triggered_at"] = timestamp

    with pytest.raises(ValueError):
        repo.create_event(valid_event)


def test_get_event_success(repo, table):
    expected = {
        "alert_id": "alert-001",
        "event_id": "event-001",
    }
    table.get_item.return_value = {"Item": expected}

    result = repo.get_event("alert-001", "event-001")

    assert result == expected
    table.get_item.assert_called_once_with(
        Key={
            "alert_id": "alert-001",
            "event_id": "event-001",
        }
    )


def test_get_event_not_found(repo, table):
    table.get_item.return_value = {}

    result = repo.get_event("alert-001", "event-001")

    assert result is None


def test_get_event_rejects_empty_alert_id(repo):
    with pytest.raises(ValueError):
        repo.get_event("", "event-001")


def test_get_event_rejects_empty_event_id(repo):
    with pytest.raises(ValueError):
        repo.get_event("alert-001", "")


def test_create_event_duplicate_returns_false(
    repo, table, valid_event
):
    table.meta.client.exceptions.ConditionalCheckFailedException = (
        type("ConditionalCheckFailedException", (Exception,), {})
    )

    table.put_item.side_effect = (
        table.meta.client.exceptions.ConditionalCheckFailedException()
    )

    result = repo.create_event(valid_event)

    assert result is False


def test_create_event_uses_duplicate_protection(
    repo, table, valid_event
):
    repo.create_event(valid_event)

    kwargs = table.put_item.call_args.kwargs

    assert "ConditionExpression" in kwargs
    assert "attribute_not_exists(alert_id)" in (
        kwargs["ConditionExpression"]
    )
    assert "attribute_not_exists(event_id)" in (
        kwargs["ConditionExpression"]
    )


def test_update_notification_status_success(repo, table):
    table.update_item.return_value = {
        "Attributes": {
            "alert_id": "alert-001",
            "event_id": "event-001",
            "notification_status": "SENT",
        }
    }

    result = repo.update_notification_status(
        alert_id="alert-001",
        event_id="event-001",
        new_status="SENT",
    )
    kwargs = table.update_item.call_args.kwargs

    assert "#updated_at" in kwargs["ExpressionAttributeNames"]
    assert ":now" in kwargs["ExpressionAttributeValues"]

    assert result["notification_status"] == "SENT"
    table.update_item.assert_called_once()



def test_update_notification_status_failed(repo, table):
    table.meta.client.exceptions.ConditionalCheckFailedException = (
        type("ConditionalCheckFailedException", (Exception,), {})
    )

    table.update_item.side_effect = (
        table.meta.client.exceptions.ConditionalCheckFailedException()
    )

    result = repo.update_notification_status(
        alert_id="alert-001",
        event_id="event-001",
        new_status="SENT",
    )

    assert result is None


@pytest.mark.parametrize(
    "status",
    ["UNKNOWN", "", None, 123],
)
def test_update_notification_status_rejects_invalid_status(
    repo, status
):
    with pytest.raises(ValueError):
        repo.update_notification_status(
            alert_id="alert-001",
            event_id="event-001",
            new_status=status,
        )


def test_update_notification_status_rejects_same_status(repo):
    with pytest.raises(ValueError):
        repo.update_notification_status(
            alert_id="alert-001",
            event_id="event-001",
            new_status="PENDING",
            expected_status="PENDING",
        )


def test_update_notification_status_uses_conditional_update(
    repo, table
):
    table.update_item.return_value = {"Attributes": {}}

    repo.update_notification_status(
        alert_id="alert-001",
        event_id="event-001",
        new_status="SENT",
    )

    kwargs = table.update_item.call_args.kwargs

    values = kwargs["ExpressionAttributeValues"]

    assert values[":new_status"] == "SENT"
    assert values[":expected_status"] == "PENDING"
    assert ":now" in values

    assert kwargs["ReturnValues"] == "ALL_NEW"


@pytest.mark.parametrize(
    "status",
    ["UNKNOWN", "", None, 123],
)
def test_update_notification_status_rejects_invalid_expected_status(
    repo, status
):
    with pytest.raises(ValueError):
        repo.update_notification_status(
            alert_id="alert-001",
            event_id="event-001",
            new_status="SENT",
            expected_status=status,
        )


@pytest.mark.parametrize(
    "alert_id",
    ["", "   ", None, 123],
)
def test_update_notification_status_rejects_invalid_alert_id(
    repo, alert_id
):
    with pytest.raises(ValueError):
        repo.update_notification_status(
            alert_id=alert_id,
            event_id="event-001",
            new_status="SENT",
        )


@pytest.mark.parametrize(
    "event_id",
    ["", "   ", None, 123],
)
def test_update_notification_status_rejects_invalid_event_id(
    repo, event_id
):
    with pytest.raises(ValueError):
        repo.update_notification_status(
            alert_id="alert-001",
            event_id=event_id,
            new_status="SENT",
        )


def test_reserve_notification_attempt_success(repo, table):
    table.update_item.return_value = {
        "Attributes": {
            "alert_id": "alert-001",
            "event_id": "event-001",
            "attempts": 1,
            "notification_status": "PENDING",
        }
    }

    result = repo.reserve_notification_attempt(
        "alert-001",
        "event-001",
    )

    assert result["attempts"] == 1
    assert result["notification_status"] == "PENDING"
    table.update_item.assert_called_once()

    kwargs = table.update_item.call_args.kwargs

    assert "#updated_at" in kwargs["ExpressionAttributeNames"]
    assert kwargs["ExpressionAttributeValues"][":now"]


def test_reserve_notification_attempt_uses_atomic_condition(
    repo, table
):
    table.update_item.return_value = {"Attributes": {}}

    repo.reserve_notification_attempt(
        "alert-001",
        "event-001",
    )

    kwargs = table.update_item.call_args.kwargs

    assert kwargs["ReturnValues"] == "ALL_NEW"
    assert kwargs["ExpressionAttributeValues"][":one"] == 1
    assert "#attempts" in kwargs["ExpressionAttributeNames"]


def test_reserve_notification_attempt_rejects_limit(
    repo, table
):
    table.meta.client.exceptions.ConditionalCheckFailedException = (
        type("ConditionalCheckFailedException", (Exception,), {})
    )

    table.update_item.side_effect = (
        table.meta.client.exceptions.ConditionalCheckFailedException()
    )

    result = repo.reserve_notification_attempt(
        "alert-001",
        "event-001",
    )

    assert result is None


@pytest.mark.parametrize(
    "alert_id",
    ["", "   ", None, 123],
)
def test_reserve_notification_attempt_rejects_invalid_alert_id(
    repo, alert_id
):
    with pytest.raises(ValueError):
        repo.reserve_notification_attempt(
            alert_id,
            "event-001",
        )


@pytest.mark.parametrize(
    "event_id",
    ["", "   ", None, 123],
)
def test_reserve_notification_attempt_rejects_invalid_event_id(
    repo, event_id
):
    with pytest.raises(ValueError):
        repo.reserve_notification_attempt(
            "alert-001",
            event_id,
        )


def test_record_notification_error_success(repo, table):
    table.update_item.return_value = {
        "Attributes": {
            "alert_id": "alert-001",
            "event_id": "event-001",
            "notification_status": "PENDING",
            "last_error": "SNS Publish failed",
        }
    }

    result = repo.record_notification_error(
        "alert-001",
        "event-001",
        "SNS Publish failed",
    )

    assert result["last_error"] == "SNS Publish failed"
    table.update_item.assert_called_once()


def test_record_notification_error_rejects_empty_message(repo):
    with pytest.raises(ValueError):
        repo.record_notification_error(
            "alert-001",
            "event-001",
            "",
        )


def test_record_notification_error_rejects_non_string(repo):
    with pytest.raises(ValueError):
        repo.record_notification_error(
            "alert-001",
            "event-001",
            None,
        )


def test_record_notification_error_rejects_long_message(repo):
    with pytest.raises(ValueError):
        repo.record_notification_error(
            "alert-001",
            "event-001",
            "x" * 1001,
        )


def test_record_notification_error_rejects_missing_event(
    repo, table
):
    table.meta.client.exceptions.ConditionalCheckFailedException = (
        type("ConditionalCheckFailedException", (Exception,), {})
    )

    table.update_item.side_effect = (
        table.meta.client.exceptions.ConditionalCheckFailedException()
    )

    result = repo.record_notification_error(
        "alert-001",
        "event-001",
        "SNS Publish failed",
    )

    assert result is None


def test_record_notification_error_uses_pending_condition(
    repo, table
):
    table.update_item.return_value = {"Attributes": {}}

    repo.record_notification_error(
        "alert-001",
        "event-001",
        "SNS Publish failed",
    )

    kwargs = table.update_item.call_args.kwargs

    assert kwargs["ExpressionAttributeValues"][":pending"] == "PENDING"
    assert kwargs["ExpressionAttributeValues"][":error"] == (
        "SNS Publish failed"
    )



def test_mark_notification_failed_success(repo, table):
    table.update_item.return_value = {
        "Attributes": {
            "alert_id": "alert-001",
            "event_id": "event-001",
            "notification_status": "FAILED",
            "attempts": 3,
            "updated_at": "2026-12-16T00:00:00+00:00",
        }
    }

    result = repo.mark_notification_failed(
        "alert-001",
        "event-001",
    )

    assert result["notification_status"] == "FAILED"
    assert result["attempts"] == 3
    assert "updated_at" in result

    kwargs = table.update_item.call_args.kwargs

    assert "#updated_at" in kwargs["ExpressionAttributeNames"]
    assert ":now" in kwargs["ExpressionAttributeValues"]

    table.update_item.assert_called_once()




def test_mark_notification_failed_uses_retry_limit_condition(
    repo, table
):
    table.update_item.return_value = {"Attributes": {}}

    repo.mark_notification_failed(
        "alert-001",
        "event-001",
    )

    kwargs = table.update_item.call_args.kwargs
    condition = kwargs["ConditionExpression"]

    assert condition is not None
    assert kwargs["ExpressionAttributeValues"][":failed"] == "FAILED"

    assert condition.get_expression()["operator"] == "AND"

    condition_values = condition.get_expression()["values"]

    assert condition_values[0].get_expression()["values"][0].name == (
        "notification_status"
    )
    assert condition_values[1].get_expression()["values"][0].name == (
        "attempts"
    )



def test_mark_notification_failed_rejects_missing_event(
    repo, table
):
    table.meta.client.exceptions.ConditionalCheckFailedException = (
        type("ConditionalCheckFailedException", (Exception,), {})
    )

    table.update_item.side_effect = (
        table.meta.client.exceptions.ConditionalCheckFailedException()
    )

    result = repo.mark_notification_failed(
        "alert-001",
        "event-001",
    )

    assert result is None


@pytest.mark.parametrize(
    "alert_id",
    ["", "   ", None, 123],
)
def test_mark_notification_failed_rejects_invalid_alert_id(
    repo, alert_id
):
    with pytest.raises(ValueError):
        repo.mark_notification_failed(
            alert_id,
            "event-001",
        )

@pytest.mark.parametrize(
    "event_id",
    ["", "   ", None, 123],
)
def test_mark_notification_failed_rejects_invalid_event_id(
    repo, event_id
):
    with pytest.raises(ValueError):
        repo.mark_notification_failed(
            "alert-001",
            event_id,
        )
