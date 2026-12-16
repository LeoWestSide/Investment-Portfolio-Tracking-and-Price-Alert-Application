import json
import logging


class NotificationWorker:
    def __init__(
        self,
        history_repo,
        sns_client,
        topic_arn,
    ):
        if history_repo is None:
            raise ValueError("history_repo is required")

        if sns_client is None:
            raise ValueError("sns_client is required")

        if not isinstance(topic_arn, str) or not topic_arn.strip():
            raise ValueError("Invalid topic_arn")

        self.history_repo = history_repo
        self.sns_client = sns_client
        self.topic_arn = topic_arn.strip()

        self.logger = logging.getLogger(__name__)

    @staticmethod
    def _build_message(event):
        return json.dumps(
            {
                "alert_id": event["alert_id"],
                "event_id": event["event_id"],
                "owner_id": event["owner_id"],
                "asset_id": event["asset_id"],
                "asset_symbol": event["asset_symbol"],
                "operator": event["operator"],
                "price": str(event["price"]),
                "threshold": str(event["threshold"]),
                "currency": event["currency"],
                "triggered_at": event["triggered_at"],
            },
            ensure_ascii=False,
        )

    def _publish(self, event):
        message = self._build_message(event)

        response = self.sns_client.publish(
            TopicArn=self.topic_arn,
            Message=message,
            Subject=f"Price Alert: {event['asset_symbol']}",
            MessageAttributes={
                "alert_id": {
                    "DataType": "String",
                    "StringValue": event["alert_id"],
                },
                "event_id": {
                    "DataType": "String",
                    "StringValue": event["event_id"],
                },
            },
        )

        return response

    def process_event(self, event):
        alert_id = event["alert_id"]
        event_id = event["event_id"]

        reservation = self.history_repo.reserve_notification_attempt(
            alert_id,
            event_id,
        )

        if not reservation:
            return {
                "status": "SKIPPED",
                "alert_id": alert_id,
                "event_id": event_id,
            }

        lock_token = reservation["notification_lock_token"]
        attempts = reservation["attempts"]

        try:
            response = self._publish(event)

        except Exception as exc:
            try:
                self.history_repo.record_notification_error(
                    alert_id,
                    event_id,
                    str(exc),
                    lock_token=lock_token,
                    attempts=attempts,
                )
            except Exception:
                self.logger.exception(
                    "Failed to record SNS error for alert_id=%s, event_id=%s",
                    alert_id,
                    event_id,
                )

            self.logger.exception(
                "SNS publish failed for alert_id=%s, event_id=%s",
                alert_id,
                event_id,
            )

            return {
                "status": "FAILED",
                "alert_id": alert_id,
                "event_id": event_id,
                "error": str(exc),
            }

        try:
            updated_event = self.history_repo.update_notification_status(
                alert_id,
                event_id,
                "SENT",
                lock_token=lock_token,
            )

            if not updated_event:
                self.logger.error(
                    "SNS accepted message but DynamoDB status update failed "
                    "for alert_id=%s, event_id=%s",
                    alert_id,
                    event_id,
                )

                return {
                    "status": "PUBLISH_SUCCEEDED_STATUS_UPDATE_FAILED",
                    "alert_id": alert_id,
                    "event_id": event_id,
                    "message_id": response.get("MessageId"),
                }

        except Exception:
            self.logger.exception(
                "SNS accepted message but DynamoDB status update raised an error "
                "for alert_id=%s, event_id=%s",
                alert_id,
                event_id,
            )

            return {
                "status": "PUBLISH_SUCCEEDED_STATUS_UPDATE_FAILED",
                "alert_id": alert_id,
                "event_id": event_id,
                "message_id": response.get("MessageId"),
            }

        return {
            "status": "SENT",
            "alert_id": alert_id,
            "event_id": event_id,
            "message_id": response.get("MessageId"),
        }

    def process_pending_events(self, limit=25):
        events = self.history_repo.get_pending_events(limit=limit)

        results = []

        for event in events:
            result = self.process_event(event)
            results.append(result)

        return {
            "total": len(events),
            "sent": sum(
                result["status"] == "SENT"
                for result in results
            ),
            "failed": sum(
                result["status"] == "FAILED"
                for result in results
            ),
            "skipped": sum(
                result["status"] == "SKIPPED"
                for result in results
            ),

            "status_update_failed": sum(
                result["status"] == "PUBLISH_SUCCEEDED_STATUS_UPDATE_FAILED"
                for result in results
            ),
            "results": results,
        }