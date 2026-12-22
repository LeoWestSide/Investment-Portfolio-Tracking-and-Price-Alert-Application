import pytest
from unittest.mock import Mock

from backend.alerts.notification_worker import NotificationWorker
from decimal import Decimal

def test_init_rejects_missing_history_repo():
    with pytest.raises(ValueError, match="history_repo is required"):
        NotificationWorker(
            history_repo=None,
            sns_client=Mock(),
            topic_arn="arn:aws:sns:us-east-1:123456789012:test",
        )


def test_init_rejects_missing_sns_client():
    with pytest.raises(ValueError, match="sns_client is required"):
        NotificationWorker(
            history_repo=Mock(),
            sns_client=None,
            topic_arn="arn:aws:sns:us-east-1:123456789012:test",
        )


@pytest.mark.parametrize("topic_arn", [None, "", "   ", 123])
def test_init_rejects_invalid_topic_arn(topic_arn):
    with pytest.raises(ValueError, match="Invalid topic_arn"):
        NotificationWorker(
            history_repo=Mock(),
            sns_client=Mock(),
            topic_arn=topic_arn,
        )


def test_init_strips_topic_arn():
    worker = NotificationWorker(
        history_repo=Mock(),
        sns_client=Mock(),
        topic_arn="  arn:aws:sns:us-east-1:123456789012:test  ",
    )

    assert worker.topic_arn == "arn:aws:sns:us-east-1:123456789012:test"

def test_build_message_serializes_event_correctly():
    event = {
        "alert_id": "alert-001",
        "event_id": "event-001",
        "owner_id": "user-001",
        "asset_id": "stock:AAPL",
        "asset_symbol": "AAPL",
        "operator": ">=",
        "price": Decimal("250.50"),
        "threshold": Decimal("250.00"),
        "currency": "USD",
        "triggered_at": "2026-12-16T10:00:00+00:00",
    }

    message = NotificationWorker._build_message(event)

    import json
    payload = json.loads(message)

    assert payload["alert_id"] == "alert-001"
    assert payload["event_id"] == "event-001"
    assert payload["asset_symbol"] == "AAPL"
    assert payload["price"] == "250.50"
    assert payload["threshold"] == "250.00"
    assert payload["currency"] == "USD"

def test_publish_calls_sns_with_correct_parameters():
    history_repo = Mock()
    sns_client = Mock()
    sns_client.publish.return_value = {"MessageId": "message-001"}

    worker = NotificationWorker(
        history_repo=history_repo,
        sns_client=sns_client,
        topic_arn="arn:aws:sns:us-east-1:123456789012:test",
    )

    event = {
        "alert_id": "alert-001",
        "event_id": "event-001",
        "owner_id": "user-001",
        "asset_id": "stock:AAPL",
        "asset_symbol": "AAPL",
        "operator": ">=",
        "price": Decimal("250.50"),
        "threshold": Decimal("250.00"),
        "currency": "USD",
        "triggered_at": "2026-12-16T10:00:00+00:00",
    }

    response = worker._publish(event)

    assert response["MessageId"] == "message-001"

    sns_client.publish.assert_called_once()

    kwargs = sns_client.publish.call_args.kwargs

    assert kwargs["TopicArn"] == worker.topic_arn
    assert kwargs["Subject"] == "Price Alert: AAPL"
    assert kwargs["MessageAttributes"]["alert_id"]["StringValue"] == "alert-001"
    assert kwargs["MessageAttributes"]["event_id"]["StringValue"] == "event-001"

    import json
    payload = json.loads(kwargs["Message"])
    assert payload["asset_symbol"] == "AAPL"

def test_process_event_skips_when_reservation_fails():
    history_repo = Mock()
    history_repo.reserve_notification_attempt.return_value = None

    sns_client = Mock()

    worker = NotificationWorker(
        history_repo=history_repo,
        sns_client=sns_client,
        topic_arn="arn:aws:sns:us-east-1:123456789012:test",
    )

    event = {
        "alert_id": "alert-001",
        "event_id": "event-001",
    }

    result = worker.process_event(event)

    assert result == {
        "status": "SKIPPED",
        "alert_id": "alert-001",
        "event_id": "event-001",
    }

    history_repo.reserve_notification_attempt.assert_called_once_with(
        "alert-001",
        "event-001",
    )
    sns_client.publish.assert_not_called()

def test_process_event_success():
    history_repo = Mock()
    history_repo.reserve_notification_attempt.return_value = {
        "notification_lock_token": "lock-001",
        "attempts": 1,
    }
    history_repo.update_notification_status.return_value = {
        "alert_id": "alert-001",
        "event_id": "event-001",
        "notification_status": "SENT",
    }

    sns_client = Mock()
    sns_client.publish.return_value = {
        "MessageId": "message-001",
    }

    worker = NotificationWorker(
        history_repo=history_repo,
        sns_client=sns_client,
        topic_arn="arn:aws:sns:us-east-1:123456789012:test",
    )

    event = {
        "alert_id": "alert-001",
        "event_id": "event-001",
        "owner_id": "user-001",
        "asset_id": "stock:AAPL",
        "asset_symbol": "AAPL",
        "operator": ">=",
        "price": Decimal("250.50"),
        "threshold": Decimal("250.00"),
        "currency": "USD",
        "triggered_at": "2026-12-16T10:00:00+00:00",
    }

    result = worker.process_event(event)

    assert result["status"] == "SENT"
    assert result["message_id"] == "message-001"

    history_repo.update_notification_status.assert_called_once_with(
        "alert-001",
        "event-001",
        "SENT",
        lock_token="lock-001",
    )

    history_repo.record_notification_error.assert_not_called()

def test_process_event_handles_sns_publish_failure():
    history_repo = Mock()
    history_repo.reserve_notification_attempt.return_value = {
        "notification_lock_token": "lock-001",
        "attempts": 2,
    }

    sns_client = Mock()
    sns_client.publish.side_effect = Exception("SNS unavailable")

    worker = NotificationWorker(
        history_repo=history_repo,
        sns_client=sns_client,
        topic_arn="arn:aws:sns:us-east-1:123456789012:test",
    )

    event = {
        "alert_id": "alert-001",
        "event_id": "event-001",
        "owner_id": "user-001",
        "asset_id": "stock:AAPL",
        "asset_symbol": "AAPL",
        "operator": ">=",
        "price": Decimal("250.50"),
        "threshold": Decimal("250.00"),
        "currency": "USD",
        "triggered_at": "2026-12-16T10:00:00+00:00",
    }

    result = worker.process_event(event)

    assert result["status"] == "FAILED"
    assert result["error"] == "SNS unavailable"

    history_repo.record_notification_error.assert_called_once_with(
        "alert-001",
        "event-001",
        "SNS unavailable",
        lock_token="lock-001",
        attempts=2,
    )

    history_repo.update_notification_status.assert_not_called()

def test_process_event_handles_status_update_failure():
    history_repo = Mock()
    history_repo.reserve_notification_attempt.return_value = {
        "notification_lock_token": "lock-001",
        "attempts": 1,
    }
    history_repo.update_notification_status.return_value = None

    sns_client = Mock()
    sns_client.publish.return_value = {
        "MessageId": "message-001",
    }

    worker = NotificationWorker(
        history_repo=history_repo,
        sns_client=sns_client,
        topic_arn="arn:aws:sns:us-east-1:123456789012:test",
    )

    event = {
        "alert_id": "alert-001",
        "event_id": "event-001",
        "owner_id": "user-001",
        "asset_id": "stock:AAPL",
        "asset_symbol": "AAPL",
        "operator": ">=",
        "price": Decimal("250.50"),
        "threshold": Decimal("250.00"),
        "currency": "USD",
        "triggered_at": "2026-12-16T10:00:00+00:00",
    }

    result = worker.process_event(event)

    assert result["status"] == "PUBLISH_SUCCEEDED_STATUS_UPDATE_FAILED"
    assert result["message_id"] == "message-001"

    history_repo.record_notification_error.assert_not_called()

def test_process_event_handles_status_update_exception():
    history_repo = Mock()
    history_repo.reserve_notification_attempt.return_value = {
        "notification_lock_token": "lock-001",
        "attempts": 1,
    }
    history_repo.update_notification_status.side_effect = Exception(
        "DynamoDB unavailable"
    )

    sns_client = Mock()
    sns_client.publish.return_value = {"MessageId": "message-001"}

    worker = NotificationWorker(
        history_repo,
        sns_client,
        "arn:aws:sns:us-east-1:123456789012:test",
    )

    event = {
        "alert_id": "alert-001",
        "event_id": "event-001",
        "owner_id": "user-001",
        "asset_id": "stock:AAPL",
        "asset_symbol": "AAPL",
        "operator": ">=",
        "price": Decimal("250.50"),
        "threshold": Decimal("250.00"),
        "currency": "USD",
        "triggered_at": "2026-12-16T10:00:00+00:00",
    }

    result = worker.process_event(event)

    assert result["status"] == "PUBLISH_SUCCEEDED_STATUS_UPDATE_FAILED"
    assert result["message_id"] == "message-001"
    history_repo.record_notification_error.assert_not_called()

def test_process_event_handles_record_error_failure():
    history_repo = Mock()
    history_repo.reserve_notification_attempt.return_value = {
        "notification_lock_token": "lock-001",
        "attempts": 2,
    }
    history_repo.record_notification_error.side_effect = Exception(
        "DynamoDB unavailable"
    )

    sns_client = Mock()
    sns_client.publish.side_effect = Exception("SNS unavailable")

    worker = NotificationWorker(
        history_repo,
        sns_client,
        "arn:aws:sns:us-east-1:123456789012:test",
    )

    event = {
        "alert_id": "alert-001",
        "event_id": "event-001",
        "owner_id": "user-001",
        "asset_id": "stock:AAPL",
        "asset_symbol": "AAPL",
        "operator": ">=",
        "price": Decimal("250.50"),
        "threshold": Decimal("250.00"),
        "currency": "USD",
        "triggered_at": "2026-12-16T10:00:00+00:00",
    }

    result = worker.process_event(event)

    assert result["status"] == "FAILED"
    assert result["error"] == "SNS unavailable"
    history_repo.update_notification_status.assert_not_called()

def test_process_pending_events_aggregates_results():
    history_repo = Mock()
    history_repo.get_pending_events.return_value = [
        {"alert_id": "alert-001", "event_id": "event-001"},
        {"alert_id": "alert-002", "event_id": "event-002"},
        {"alert_id": "alert-003", "event_id": "event-003"},
        {"alert_id": "alert-004", "event_id": "event-004"},
    ]

    worker = NotificationWorker(
        history_repo,
        Mock(),
        "arn:aws:sns:us-east-1:123456789012:test",
    )

    worker.process_event = Mock(side_effect=[
        {"status": "SENT"},
        {"status": "FAILED"},
        {"status": "SKIPPED"},
        {"status": "PUBLISH_SUCCEEDED_STATUS_UPDATE_FAILED"},
    ])

    result = worker.process_pending_events(limit=10)

    assert result["total"] == 4
    assert result["sent"] == 1
    assert result["failed"] == 1
    assert result["skipped"] == 1
    assert result["status_update_failed"] == 1
    assert len(result["results"]) == 4

    history_repo.get_pending_events.assert_called_once_with(limit=10)
    assert worker.process_event.call_count == 4