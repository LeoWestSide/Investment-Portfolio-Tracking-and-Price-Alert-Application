
import logging

from backend.alerts.alert_evaluator_runtime import (
    run_active_alert_evaluation,
)

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def lambda_handler(event, context):
    """
    AWS Lambda entry point for scheduled alert evaluation.
    """
    logger.info("Starting scheduled alert evaluation")

    result = run_active_alert_evaluation(limit=100)

    logger.info(
        (
            "Alert evaluation completed: "
            "total=%s, successful=%s, failed=%s, "
            "triggered=%s, skipped=%s"
        ),
        result["total"],
        result["successful"],
        result["failed"],
        result["triggered"],
        result["skipped"],
    )

    return {
        "statusCode": 200,
        "body": result,
    }
