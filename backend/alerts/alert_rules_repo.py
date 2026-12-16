
from datetime import datetime, timezone

from boto3.dynamodb.conditions import Attr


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
    def _validate_id(value, field_name):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Invalid {field_name}")

   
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

        # Server-managed fields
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

        if not isinstance(expected_version, int) or (
            isinstance(expected_version, bool)
            or expected_version < 1
        ):
            raise ValueError("Invalid expected_version")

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
        }

        expression_values = {
            ":updated_at": updated_at,
            ":one": 1,
            ":owner_id": owner_id,
            ":expected_version": expected_version,
        }

        set_expressions = [
            "#updated_at = :updated_at",
            "#version = #version + :one",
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
                    Attr("owner_id").eq(owner_id)
                    & Attr("version").eq(expected_version)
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
