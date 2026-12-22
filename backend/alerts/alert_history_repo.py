
from uuid import uuid4
from datetime import timedelta
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from boto3.dynamodb.conditions import Attr


class AlertHistoryRepository:
    TABLE_NAME = "AlertHistory"

    MAX_RETRY_ATTEMPTS = 3
    NOTIFICATION_LEASE_SECONDS = 300

    REQUIRED_FIELDS = {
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
    }

    VALID_OPERATORS = {"GT", "GTE", "LT", "LTE"}

    VALID_NOTIFICATION_STATUSES = {
        "PENDING",
        "SENT",
        "FAILED",
    }

    def __init__(self, table):
        self.table = table

    @staticmethod
    def _validate_id(value, field_name):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Invalid {field_name}")

    @staticmethod
    def _validate_decimal(value, field_name):
        try:
            result = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError(f"Invalid {field_name}") from None

        if not result.is_finite() or result <= 0:
            raise ValueError(
                f"{field_name} must be positive and finite"
            )

        return result

    @staticmethod
    def _validate_timestamp(value):
        if not isinstance(value, str):
            raise ValueError("Invalid triggered_at")

        try:
            parsed = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )
        except ValueError:
            raise ValueError("Invalid triggered_at") from None

        if parsed.tzinfo is None:
            raise ValueError("triggered_at must include timezone")

    def _prepare_event(self, event):
        if not isinstance(event, dict):
            raise ValueError("Event must be a dictionary")

        missing = self.REQUIRED_FIELDS - event.keys()

        if missing:
            raise ValueError(
                f"Missing required fields: {sorted(missing)}"
            )

        self._validate_id(event["alert_id"], "alert_id")
        self._validate_id(event["event_id"], "event_id")
        self._validate_id(event["owner_id"], "owner_id")
        self._validate_id(event["asset_id"], "asset_id")
        self._validate_id(event["asset_symbol"], "asset_symbol")

        if event["operator"] not in self.VALID_OPERATORS:
            raise ValueError("Invalid operator")

        if event["notification_status"] not in (
            self.VALID_NOTIFICATION_STATUSES
        ):
            raise ValueError("Invalid notification_status")

        if (
            not isinstance(event["currency"], str)
            or len(event["currency"]) != 3
            or not event["currency"].isalpha()
            or event["currency"] != event["currency"].upper()
        ):
            raise ValueError("Invalid currency")

        self._validate_decimal(event["price"], "price")
        self._validate_decimal(event["threshold"], "threshold")
        self._validate_timestamp(event["triggered_at"])

        new_event = dict(event)

        new_event["price"] = Decimal(str(event["price"]))
        new_event["threshold"] = Decimal(str(event["threshold"]))

        return new_event
    def create_event(self, event):
        new_event = self._prepare_event(event)

        try:
            self.table.put_item(
                Item=new_event,
                ConditionExpression=(
                    "attribute_not_exists(alert_id) "
                    "AND attribute_not_exists(event_id)"
                ),
            )
            return True

        except (
            self.table.meta.client.exceptions.ConditionalCheckFailedException
        ):
            return False

    def get_event(self, alert_id, event_id):
        self._validate_id(alert_id, "alert_id")
        self._validate_id(event_id, "event_id")

        response = self.table.get_item(
            Key={
                "alert_id": alert_id,
                "event_id": event_id,
            }
        )

        return response.get("Item")

    
    def update_notification_status(
        self,
        alert_id,
        event_id,
        new_status,
        expected_status="PENDING",
        lock_token = None,
    ):
        self._validate_id(alert_id, "alert_id")
        self._validate_id(event_id, "event_id")

        if new_status not in self.VALID_NOTIFICATION_STATUSES:
            raise ValueError("Invalid notification_status")

        if expected_status not in self.VALID_NOTIFICATION_STATUSES:
            raise ValueError("Invalid expected_status")

        if not isinstance(lock_token, str) or not lock_token.strip():
            raise ValueError("Invalid lock_token")
        if new_status == expected_status:
            raise ValueError("Status must change")

        try:
            response = self.table.update_item(
                Key={
                    "alert_id": alert_id,
                    "event_id": event_id,
                },
                UpdateExpression=(
                "SET #status = :new_status, "
                "#updated_at = :now "
                "REMOVE #lock_token, #lease_until"

),
                ConditionExpression=(
                    "attribute_exists(alert_id) "
                    "AND attribute_exists(event_id) "
                    "AND #status = :expected_status "
                    "AND #lock_token = :lock_token "
                    "AND #lease_until > :now"
                ),
                ExpressionAttributeNames={
                    "#status": "notification_status",
                    "#updated_at": "updated_at",
                    "#lock_token": "notification_lock_token",
                    "#lease_until": "notification_lease_until",
                },
                ExpressionAttributeValues={
                    ":new_status": new_status,
                    ":expected_status": expected_status,
                    ":now": datetime.now(timezone.utc).isoformat(),
                    ":lock_token": lock_token,
                },
                ReturnValues="ALL_NEW",
            )
            return response.get("Attributes")

        except (
            self.table.meta.client.exceptions.ConditionalCheckFailedException
        ):
            return None

    
    def reserve_notification_attempt(
        self,
        alert_id,
        event_id,
    ):
        self._validate_id(alert_id, "alert_id")
        self._validate_id(event_id, "event_id")

        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        lease_until = (
            now + timedelta(seconds=self.NOTIFICATION_LEASE_SECONDS)
        ).isoformat()
        lock_token = str(uuid4())

        try:
            response = self.table.update_item(
                Key={
                    "alert_id": alert_id,
                    "event_id": event_id,
                },
                UpdateExpression=(
                    "SET #attempted_at = :now, "
                    "#lease_until = :lease_until, "
                    "#lock_token = :lock_token, "
                    "#updated_at = :now "
                    "ADD #attempts :one"
                ),
                ConditionExpression=(
                    Attr("notification_status").eq("PENDING")
                    & (
                        Attr("attempts").not_exists()
                        | Attr("attempts").lt(self.MAX_RETRY_ATTEMPTS)
                    )
                    & (
                        Attr("notification_lease_until").not_exists()
                        | Attr("notification_lease_until").lte(now_iso)
                    )
                ),
                ExpressionAttributeNames={
                    "#attempted_at": "last_attempt_at",
                    "#attempts": "attempts",
                    "#lease_until": "notification_lease_until",
                    "#lock_token": "notification_lock_token",
                    "#updated_at": "updated_at",
                },
                ExpressionAttributeValues={
                    ":now": now_iso,
                    ":lease_until": lease_until,
                    ":lock_token": lock_token,
                    ":one": 1,
                },
                ReturnValues="ALL_NEW",
            )

            return response.get("Attributes")

        except (
            self.table.meta.client.exceptions.ConditionalCheckFailedException
        ):
            return None

    
    def record_notification_error(
        self,
        alert_id,
        event_id,
        error_message,
        lock_token=None,
        attempts=None,
    ):
        self._validate_id(alert_id, "alert_id")
        self._validate_id(event_id, "event_id")

        if (
            not isinstance(error_message, str)
            or not error_message.strip()
        ):
            raise ValueError("Invalid error_message")

        if not isinstance(lock_token, str) or not lock_token.strip():
            raise ValueError("Invalid lock_token")

        if (
            not isinstance(attempts, int)
            or isinstance(attempts, bool)
            or attempts < 1
            or attempts > self.MAX_RETRY_ATTEMPTS
        ):
            raise ValueError("Invalid attempts")

        error_message = error_message.strip()

        if len(error_message) > 1000:
            raise ValueError("error_message is too long")

        now = datetime.now(timezone.utc).isoformat()

        update_expression = (
            "SET #last_error = :error, "
            "#updated_at = :now "
        )

        expression_values = {
            ":error": error_message,
            ":now": now,
            ":pending": "PENDING",
            ":lock_token": lock_token,
            ":attempts": attempts,
        }

        if attempts >= self.MAX_RETRY_ATTEMPTS:
            update_expression += ", #status = :failed "
            expression_values[":failed"] = "FAILED"

        update_expression += (
            "REMOVE #lock_token, #lease_until"
        )

        try:
            response = self.table.update_item(
                Key={
                    "alert_id": alert_id,
                    "event_id": event_id,
                },
                UpdateExpression=update_expression,
                ConditionExpression=(
                    "attribute_exists(alert_id) "
                    "AND attribute_exists(event_id) "
                    "AND #status = :pending "
                    "AND #lock_token = :lock_token "
                    "AND #lease_until > :now "
                    "AND #attempts = :attempts"
                ),
                ExpressionAttributeNames={
                    "#last_error": "last_error",
                    "#updated_at": "updated_at",
                    "#status": "notification_status",
                    "#lock_token": "notification_lock_token",
                    "#lease_until": "notification_lease_until",
                    "#attempts": "attempts",
                },
                ExpressionAttributeValues=expression_values,
                ReturnValues="ALL_NEW",
            )

            return response.get("Attributes")

        except (
            self.table.meta.client.exceptions.ConditionalCheckFailedException
        ):
            return None
    def mark_notification_failed(
        self,
        alert_id,
        event_id,
        lock_token = None,
    ):
        self._validate_id(alert_id, "alert_id")
        self._validate_id(event_id, "event_id")

        if not isinstance(lock_token, str) or not lock_token.strip():
            raise ValueError("Invalid lock_token")

        try:
            response = self.table.update_item(
                Key={
                    "alert_id": alert_id,
                    "event_id": event_id,
                },
                UpdateExpression=(
                    "SET #status = :failed, "
                    "#updated_at = :now"
),
                ConditionExpression=(
                    Attr("notification_status").eq("PENDING")
                    & Attr("attempts").gte(self.MAX_RETRY_ATTEMPTS)
                    & Attr("notification_lock_token").eq(lock_token)
                    & Attr("notification_lease_until").gt(
                        datetime.now(timezone.utc).isoformat()
                    )
                ),
                ExpressionAttributeNames={
                    "#status": "notification_status",
                    "#updated_at": "updated_at",
                },
                ExpressionAttributeValues={
                    ":failed": "FAILED",
                    ":now": datetime.now(timezone.utc).isoformat(),
                },
                ReturnValues="ALL_NEW",
            )

            return response.get("Attributes")

        except (
            self.table.meta.client.exceptions.ConditionalCheckFailedException
        ):
            return None
    def get_pending_events(self, limit=25):
        if (
            not isinstance(limit, int)
            or isinstance(limit, bool)
            or limit < 1
            or limit > 100
        ):
            raise ValueError("Invalid limit")

        events = []
        scan_kwargs = {
            "FilterExpression": Attr("notification_status").eq("PENDING"),
            "Limit": limit,
        }

        while len(events) < limit:
            response = self.table.scan(**scan_kwargs)

            events.extend(response.get("Items", []))

            last_key = response.get("LastEvaluatedKey")

            if not last_key:
                break

            scan_kwargs["ExclusiveStartKey"] = last_key

        return events[:limit]



