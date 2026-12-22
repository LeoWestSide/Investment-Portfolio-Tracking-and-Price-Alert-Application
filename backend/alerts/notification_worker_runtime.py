
import os

import boto3
from dotenv import load_dotenv

from backend.alerts.alert_history_repo import AlertHistoryRepository
from backend.alerts.notification_worker import NotificationWorker


def create_notification_worker():
    """
    Initialize AWS dependencies and create NotificationWorker.

    AWS clients are created only when this function is called.
    """
    load_dotenv()

    aws_region = os.getenv("AWS_REGION", "us-east-1")
    history_table_name = os.getenv("ALERT_HISTORY_TABLE")
    topic_arn = os.getenv("SNS_TOPIC_ARN")

    if not history_table_name:
        raise ValueError("ALERT_HISTORY_TABLE is not configured")

    if not topic_arn or not topic_arn.strip():
        raise ValueError("SNS_TOPIC_ARN is not configured")

    dynamodb = boto3.resource(
        "dynamodb",
        region_name=aws_region,
    )

    sns_client = boto3.client(
        "sns",
        region_name=aws_region,
    )

    history_table = dynamodb.Table(history_table_name)
    history_repo = AlertHistoryRepository(history_table)

    return NotificationWorker(
        history_repo=history_repo,
        sns_client=sns_client,
        topic_arn=topic_arn,
    )


def run_pending_notifications(limit=25):
    """
    Process pending notification events.
    """
    worker = create_notification_worker()
    return worker.process_pending_events(limit=limit)
