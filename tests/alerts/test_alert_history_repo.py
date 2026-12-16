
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
        lock_token="test-lock-token",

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
        lock_token="test-lock-token",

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
            lock_token="test-lock-token",

        )


def test_update_notification_status_rejects_same_status(repo):
    with pytest.raises(ValueError):
        repo.update_notification_status(
            alert_id="alert-001",
            event_id="event-001",
            new_status="PENDING",
            expected_status="PENDING",
            lock_token="test-lock-token",

        )


def test_update_notification_status_uses_conditional_update(
    repo, table
):
    table.update_item.return_value = {"Attributes": {}}

    repo.update_notification_status(
        alert_id="alert-001",
        event_id="event-001",
        new_status="SENT",
        lock_token="test-lock-token",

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
            lock_token="test-lock-token",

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
            lock_token="test-lock-token",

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
            lock_token="test-lock-token",

        )


def test_reserve_notification_attempt_success(repo, table):
    table.update_item.return_value = {
        "Attributes": {
            "alert_id": "alert-001",
            "event_id": "event-001",
            "attempts": 1,
            "notification_status": "PENDING",
            "notification_lock_token": "test-lock-token",
        "notification_lease_until": "2026-12-16T12:00:00+00:00",
        }
    }

    result = repo.reserve_notification_attempt(
        "alert-001",
        "event-001",
    )

    assert result["attempts"] == 1
    assert result["notification_status"] == "PENDING"
    assert result["notification_lock_token"]
    assert result["notification_lease_until"]

    table.update_item.assert_called_once()

    kwargs = table.update_item.call_args.kwargs

    assert "#updated_at" in kwargs["ExpressionAttributeNames"]
    assert kwargs["ExpressionAttributeValues"][":now"]
    assert kwargs["ExpressionAttributeValues"][":lock_token"]
    assert kwargs["ExpressionAttributeValues"][":lease_until"]
    assert kwargs["ExpressionAttributeValues"][":one"] == 1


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

    names = kwargs["ExpressionAttributeNames"]
    assert names["#attempts"] == "attempts"
    assert names["#lock_token"] == "notification_lock_token"
    assert names["#lease_until"] == "notification_lease_until"

    condition = kwargs["ConditionExpression"]

    assert condition.get_expression()["operator"] == "AND"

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
            "attempts": 1,
        }
    }

    result = repo.record_notification_error(
        "alert-001",
        "event-001",
        "SNS Publish failed",
        lock_token="test-lock-token",
        attempts=1,
    )

    assert result["last_error"] == "SNS Publish failed"
    assert result["notification_status"] == "PENDING"

    table.update_item.assert_called_once()
    call_kwargs = table.update_item.call_args.kwargs

    assert "REMOVE #lock_token, #lease_until" in (
        call_kwargs["UpdateExpression"]
    )

    assert call_kwargs["ExpressionAttributeValues"][":attempts"] == 1
    assert call_kwargs["ExpressionAttributeValues"][":lock_token"] == (
        "test-lock-token"
    )

def test_record_notification_error_marks_failed_after_max_attempts(repo, table):
    table.update_item.return_value = {
        "Attributes": {
            "alert_id": "alert-001",
            "event_id": "event-001",
            "notification_status": "FAILED",
            "last_error": "SNS Publish failed",
            "attempts": 3,
        }
    }

    result = repo.record_notification_error(
        "alert-001",
        "event-001",
        "SNS Publish failed",
        lock_token="test-lock-token",
        attempts=3,
    )

    assert result["last_error"] == "SNS Publish failed"
    assert result["notification_status"] == "FAILED"

    table.update_item.assert_called_once()
    call_kwargs = table.update_item.call_args.kwargs

    assert "REMOVE #lock_token, #lease_until" in (
        call_kwargs["UpdateExpression"]
    )

    assert call_kwargs["ExpressionAttributeValues"][":attempts"] == 3
    assert call_kwargs["ExpressionAttributeValues"][":lock_token"] == (
        "test-lock-token"
    )


def test_record_notification_error_rejects_empty_message(repo):
    with pytest.raises(ValueError):
        repo.record_notification_error(
            "alert-001",
            "event-001",
            "",
            lock_token="test-lock-token",

        )


def test_record_notification_error_rejects_non_string(repo):
    with pytest.raises(ValueError):
        repo.record_notification_error(
            "alert-001",
            "event-001",
            None,
            lock_token="test-lock-token",

        )


def test_record_notification_error_rejects_long_message(repo):
    with pytest.raises(ValueError):
        repo.record_notification_error(
            "alert-001",
            "event-001",
            "x" * 1001,
            lock_token="test-lock-token",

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
        lock_token="test-lock-token",
        attempts=1,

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
        lock_token="test-lock-token",
        attempts=1,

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
        lock_token="test-lock-token",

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
        lock_token="test-lock-token",

    )

    kwargs = table.update_item.call_args.kwargs
    condition = kwargs["ConditionExpression"]

    def collect_condition_names(node):
        expression = node.get_expression()
        names = []

        for value in expression["values"]:
            if hasattr(value, "get_expression"):
                names.extend(collect_condition_names(value))
            elif hasattr(value, "name"):
                names.append(value.name)

        return names


    condition_names = collect_condition_names(condition)

    assert "notification_status" in condition_names
    assert "attempts" in condition_names
    assert "notification_lock_token" in condition_names
    assert "notification_lease_until" in condition_names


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
        lock_token="test-lock-token",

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
            lock_token="test-lock-token",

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
            lock_token="test-lock-token",

        )

def test_get_pending_events_success(repo, table):
    pending_events = [
        {
            "alert_id": "alert-001",
            "event_id": "event-001",
            "notification_status": "PENDING",
        },
        {
            "alert_id": "alert-002",
            "event_id": "event-002",
            "notification_status": "PENDING",
        },
    ]

    table.scan.return_value = {
        "Items": pending_events,
    }

    result = repo.get_pending_events()

    assert result == pending_events
    assert len(result) == 2

    table.scan.assert_called_once()
    assert table.scan.call_args.kwargs["Limit"] == 25

def test_get_pending_events_handles_pagination(repo, table):
    first_page = [
        {
            "alert_id": "alert-001",
            "event_id": "event-001",
            "notification_status": "PENDING",
        }
    ]

    second_page = [
        {
            "alert_id": "alert-002",
            "event_id": "event-002",
            "notification_status": "PENDING",
        }
    ]

    table.scan.side_effect = [
        {
            "Items": first_page,
            "LastEvaluatedKey": {
                "alert_id": "alert-001",
                "event_id": "event-001",
            },
        },
        {
            "Items": second_page,
        },
    ]

    result = repo.get_pending_events(limit=2)

    assert result == first_page + second_page
    assert table.scan.call_count == 2

    second_call = table.scan.call_args_list[1].kwargs

    assert second_call["ExclusiveStartKey"] == {
        "alert_id": "alert-001",
        "event_id": "event-001",
    }