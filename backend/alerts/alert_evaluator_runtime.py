
import os
import logging

import boto3
from dotenv import load_dotenv

from backend.alerts.alert_rules_repo import AlertRulesRepository
from backend.alerts.alert_history_repo import AlertHistoryRepository
from backend.alerts.alert_evaluation_service import AlertEvaluationService
from backend.storage.latest_prices_repo import LatestPricesRepository


logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def create_alert_evaluation_service():
    """
    Initialize AWS dependencies and create AlertEvaluationService.

    AWS clients are created only when this function is called.
    """
    load_dotenv()

    aws_region = os.getenv("AWS_REGION", "us-east-1")

    rules_table_name = os.getenv("ALERT_RULES_TABLE")
    prices_table_name = os.getenv("LATEST_PRICES_TABLE")
    history_table_name = os.getenv("ALERT_HISTORY_TABLE")

    if not rules_table_name:
        raise ValueError("ALERT_RULES_TABLE is not configured")

    if not prices_table_name:
        raise ValueError("LATEST_PRICES_TABLE is not configured")

    if not history_table_name:
        raise ValueError("ALERT_HISTORY_TABLE is not configured")

    dynamodb = boto3.resource(
        "dynamodb",
        region_name=aws_region,
    )

    rules_table = dynamodb.Table(rules_table_name)
    prices_table = dynamodb.Table(prices_table_name)
    history_table = dynamodb.Table(history_table_name)

    logger.info(
        "Alert evaluation dependencies initialized: "
        "AlertRules=%s, LatestPrices=%s, AlertHistory=%s, region=%s",
        rules_table.name,
        prices_table.name,
        history_table.name,
        rules_table.meta.client.meta.region_name,
    )

    rules_repo = AlertRulesRepository(rules_table)
    prices_repo = LatestPricesRepository(prices_table)
    history_repo = AlertHistoryRepository(history_table)

    return AlertEvaluationService(
        rules_repo=rules_repo,
        prices_repo=prices_repo,
        history_repo=history_repo,
    )


def run_active_alert_evaluation(limit=100, now=None):
    """
    Evaluate active alert rules.
    """
    service = create_alert_evaluation_service()

    return service.evaluate_active_rules(
        now=now,
        limit=limit,
    )
