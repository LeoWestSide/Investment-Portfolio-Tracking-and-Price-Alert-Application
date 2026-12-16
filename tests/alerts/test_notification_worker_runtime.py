
from unittest.mock import Mock

import pytest

from backend.alerts import notification_worker_runtime as runtime


def test_create_notification_worker_success(monkeypatch):
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("ALERT_HISTORY_TABLE", "AlertHistory")
    monkeypatch.setenv("SNS_TOPIC_ARN", "arn:aws:sns:us-east-1:123456789012:test")

    monkeypatch.setattr(runtime, "load_dotenv", lambda: None)
    dynamodb = Mock()
    sns_client = Mock()
    table = Mock()

    dynamodb.Table.return_value = table

    monkeypatch.setattr(
        runtime.boto3,
        "resource",
        Mock(return_value=dynamodb),
    )
    monkeypatch.setattr(
        runtime.boto3,
        "client",
        Mock(return_value=sns_client),
    )

    worker = runtime.create_notification_worker()

    assert worker.history_repo.table == table
    assert worker.sns_client == sns_client
    assert worker.topic_arn == "arn:aws:sns:us-east-1:123456789012:test"


def test_create_notification_worker_rejects_missing_table(monkeypatch):
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.delenv("ALERT_HISTORY_TABLE", raising=False)
    monkeypatch.setenv(
    "SNS_TOPIC_ARN",
    "arn:aws:sns:us-east-1:123456789012:test"
)
    monkeypatch.setattr(runtime, "load_dotenv", lambda: None)

    with pytest.raises(ValueError, match="ALERT_HISTORY_TABLE"):
        runtime.create_notification_worker()


def test_create_notification_worker_rejects_missing_topic(monkeypatch):
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("ALERT_HISTORY_TABLE", "AlertHistory")
    monkeypatch.delenv("SNS_TOPIC_ARN", raising=False)
    monkeypatch.setattr(runtime, "load_dotenv", lambda: None)
    with pytest.raises(ValueError, match="SNS_TOPIC_ARN"):
        runtime.create_notification_worker()


def test_run_pending_notifications(monkeypatch):
    worker = Mock()
    worker.process_pending_events.return_value = {
        "total": 2,
        "sent": 2,
        "failed": 0,
        "skipped": 0,
        "status_update_failed": 0,
        "results": [],
    }

    monkeypatch.setattr(
        runtime,
        "create_notification_worker",
        Mock(return_value=worker),
    )

    result = runtime.run_pending_notifications(limit=10)

    worker.process_pending_events.assert_called_once_with(limit=10)
    assert result["total"] == 2
    assert result["sent"] == 2
