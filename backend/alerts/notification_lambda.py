import logging

from backend.alerts.notification_worker_runtime import (
    run_pending_notifications,
)

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def lambda_handler(event, context):
    """
    AWS Lambda entry point for scheduled notification processing.
    """
    logger.info("Starting scheduled notification processing")

    result = run_pending_notifications(limit=25)

    logger.info(
        "Notification processing completed: total=%s, sent=%s, "
        "failed=%s, skipped=%s",
        result["total"],
        result["sent"],
        result["failed"],
        result["skipped"],
    )

    return {
        "statusCode": 200,
        "body": result,
    }
