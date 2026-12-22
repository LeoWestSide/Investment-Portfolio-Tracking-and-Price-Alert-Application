
import logging
from decimal import Decimal
from datetime import datetime, timezone

from boto3.dynamodb.conditions import Attr
from boto3.dynamodb.types import TypeSerializer
from botocore.exceptions import ClientError


logger = logging.getLogger(__name__)


class AlertRulesRepository:
    TABLE_NAME = "AlertRules"

    PROTECTED_FIELDS = {
        "alert_id",
        "owner_id",
        "created_at",
        "version",
    }

    ALLOWED_UPDATE_FIELDS = {
        "portfolio_id",
        "asset_id",
        "asset_symbol",
        "asset_type",
        "alert_type",
        "operator",
        "threshold",
        "currency",
        "enabled",
        "status",
        "cooldown_seconds",
        "last_triggered_at",
        "last_evaluated_at",
        "condition_met",
    }

    def __init__(self, table):
        self.table = table

    @staticmethod
    def _serialize_value(value):
        serializer = TypeSerializer()
        return serializer.serialize(value)

    @classmethod
    def _serialize_item(cls, item):
        return {
            key: cls._serialize_value(value)
            for key, value in item.items()
        }

    @staticmethod
    def _validate_id(value, field_name):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Invalid {field_name}")

    @staticmethod
    def _validate_expected_version(value):
        if isinstance(value, bool):
            raise ValueError("Invalid expected_version")

        if isinstance(value, int):
            if value < 1:
                raise ValueError("Invalid expected_version")
            return value

        if isinstance(value, Decimal):
            if (
                not value.is_finite()
                or value < 1
                or value != value.to_integral_value()
            ):
                raise ValueError("Invalid expected_version")

            return int(value)

        raise ValueError("Invalid expected_version")

    def create_rule(self, item):
        if not isinstance(item, dict):
            raise ValueError("Rule must be a dictionary")

        required_fields = {
            "alert_id",
            "owner_id",
        }

        missing = required_fields - item.keys()

        if missing:
            raise ValueError(
                f"Missing required fields: {sorted(missing)}"
            )

        self._validate_id(item["alert_id"], "alert_id")
        self._validate_id(item["owner_id"], "owner_id")

        now = datetime.now(timezone.utc).isoformat()

        new_item = dict(item)

        new_item["version"] = 1
        new_item["created_at"] = now
        new_item["updated_at"] = now

        try:
            self.table.put_item(
                Item=new_item,
                ConditionExpression=Attr("alert_id").not_exists(),
            )
            return True

        except (
            self.table.meta.client.exceptions.ConditionalCheckFailedException
        ):
            return False

    def get_rule(self, alert_id):
        self._validate_id(alert_id, "alert_id")

        response = self.table.get_item(
            Key={"alert_id": alert_id}
        )

        return response.get("Item")

    def update_rule(
        self,
        alert_id,
        owner_id,
        updates,
        expected_version,
    ):
        self._validate_id(alert_id, "alert_id")
        self._validate_id(owner_id, "owner_id")

        if not isinstance(updates, dict) or not updates:
            raise ValueError("Updates must be a non-empty dictionary")

        expected_version = self._validate_expected_version(
            expected_version
        )

        protected = self.PROTECTED_FIELDS.intersection(updates)

        if protected:
            raise ValueError(
                f"Cannot update protected fields: {sorted(protected)}"
            )

        invalid = updates.keys() - self.ALLOWED_UPDATE_FIELDS

        if invalid:
            raise ValueError(
                f"Unsupported update fields: {sorted(invalid)}"
            )

        updated_at = datetime.now(timezone.utc).isoformat()

        expression_names = {
            "#updated_at": "updated_at",
            "#version": "version",
            "#owner_id": "owner_id",
        }

        expression_values = {
            ":updated_at": updated_at,
            ":owner_id": owner_id,
            ":expected_version": expected_version,
            ":next_version": expected_version + 1,
        }

        set_expressions = [
            "#updated_at = :updated_at",
            "#version = :next_version",
        ]

        for index, (field, value) in enumerate(updates.items()):
            name_key = f"#field{index}"
            value_key = f":value{index}"

            expression_names[name_key] = field
            expression_values[value_key] = value

            set_expressions.append(
                f"{name_key} = {value_key}"
            )

        try:
            response = self.table.update_item(
                Key={"alert_id": alert_id},
                UpdateExpression="SET " + ", ".join(set_expressions),
                ConditionExpression=(
                    "#owner_id = :owner_id "
                    "AND #version = :expected_version"
                ),
                ExpressionAttributeNames=expression_names,
                ExpressionAttributeValues=expression_values,
                ReturnValues="ALL_NEW",
            )

            return response.get("Attributes")

        except (
            self.table.meta.client.exceptions.ConditionalCheckFailedException
        ):
            return None

    def transact_trigger(
        self,
        alert_id,
        owner_id,
        updates,
        expected_version,
        event,
        history_repo,
    ):
        self._validate_id(alert_id, "alert_id")
        self._validate_id(owner_id, "owner_id")

        if not isinstance(updates, dict) or not updates:
            raise ValueError("Updates must be a non-empty dictionary")

        expected_version = self._validate_expected_version(
            expected_version
        )

        protected = self.PROTECTED_FIELDS.intersection(updates)

        if protected:
            raise ValueError(
                f"Cannot update protected fields: {sorted(protected)}"
            )

        invalid = updates.keys() - self.ALLOWED_UPDATE_FIELDS

        if invalid:
            raise ValueError(
                f"Unsupported update fields: {sorted(invalid)}"
            )

        prepared_event = history_repo._prepare_event(event)

        if prepared_event.get("alert_id") != alert_id:
            raise ValueError("Event alert_id mismatch")

        if prepared_event.get("owner_id") != owner_id:
            raise ValueError("Event owner_id mismatch")

        now = datetime.now(timezone.utc).isoformat()

        expression_names = {
            "#owner_id": "owner_id",
            "#version": "version",
            "#updated_at": "updated_at",
        }

        expression_values = {
            ":owner_id": owner_id,
            ":expected_version": expected_version,
            ":next_version": expected_version + 1,
            ":updated_at": now,
        }

        set_expressions = [
            "#version = :next_version",
            "#updated_at = :updated_at",
        ]

        for index, (field, value) in enumerate(updates.items()):
            name_key = f"#field{index}"
            value_key = f":value{index}"

            expression_names[name_key] = field
            expression_values[value_key] = value

            set_expressions.append(
                f"{name_key} = {value_key}"
            )

        serializer = TypeSerializer()

        serialized_values = {
            key: serializer.serialize(value)
            for key, value in expression_values.items()
        }
        try:
            self.table.meta.client.transact_write_items(
                TransactItems=[
                    {
                        "Update": {
                            "TableName": self.table.name,
                            "Key": {"alert_id": alert_id},
                            "UpdateExpression": (
                                "SET " + ", ".join(set_expressions)
                            ),
                            "ConditionExpression": (
                                "#owner_id = :owner_id "
                                "AND #version = :expected_version"
                            ),
                            "ExpressionAttributeNames": expression_names,
                            "ExpressionAttributeValues": expression_values,
                        }
                    },
                    {
                        "Put": {
                            "TableName": history_repo.table.name,
                            "Item": prepared_event,
                            "ConditionExpression": (
                                "attribute_not_exists(alert_id) "
                                "AND attribute_not_exists(event_id)"
                            ),
                        }
                    },
                ]
            )

            return True

        except ClientError as exc:
            error_code = exc.response.get("Error", {}).get("Code")

            logger.exception(
                "Alert transaction failed: "
                "error_code=%s, cancellation_reasons=%s",
                error_code,
                exc.response.get("CancellationReasons"),
            )

            if error_code == "TransactionCanceledException":
                cancellation_reasons = exc.response.get(
                    "CancellationReasons",
                    [],
                )

                logger.error(
                    "Alert trigger transaction canceled: "
                    "alert_id=%s, reasons=%s",
                    alert_id,
                    cancellation_reasons,
                )

                return False

            raise

    def list_active_rules(self, limit=100):
        if (
            not isinstance(limit, int)
            or isinstance(limit, bool)
            or limit < 1
        ):
            raise ValueError("Invalid limit")

        rules = []

        scan_kwargs = {
            "FilterExpression": (
                Attr("enabled").eq(True)
                & Attr("status").eq("ACTIVE")
            ),
            "Limit": limit,
        }

        while True:
            response = self.table.scan(**scan_kwargs)
            rules.extend(response.get("Items", []))

            last_key = response.get("LastEvaluatedKey")

            if not last_key:
                break

            scan_kwargs["ExclusiveStartKey"] = last_key

        return rules

    def delete_rule(
        self,
        alert_id,
        owner_id,
        expected_version,
    ):
        return self.update_rule(
            alert_id=alert_id,
            owner_id=owner_id,
            updates={
                "enabled": False,
                "status": "DELETED",
            },
            expected_version=expected_version,
        )
