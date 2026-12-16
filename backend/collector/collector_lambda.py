
import json
import logging

from backend.collector.collector_runtime import build_price_collector


logger = logging.getLogger()
logger.setLevel(logging.INFO)


def lambda_handler(event, context):
    try:
        collector = build_price_collector()
        result = collector.collect_all()

        logger.info(
            "Collector execution completed: total=%s successful=%s failed=%s",
            result["total"],
            result["successful"],
            result["failed"],
        )

        return {
            "statusCode": 200 if result["failed"] == 0 else 207,
            "body": json.dumps(result, default=str),
        }

    except Exception:
        logger.exception("Collector Lambda execution failed")

        return {
            "statusCode": 500,
            "body": json.dumps({
                "status": "ERROR",
                "message": "Collector execution failed",
            }),
        }

