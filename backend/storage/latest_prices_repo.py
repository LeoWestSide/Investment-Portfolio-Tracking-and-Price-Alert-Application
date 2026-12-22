
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from boto3.dynamodb.conditions import Attr


class LatestPricesRepository:
    TABLE_NAME = "LatestPrices"

    REQUIRED_FIELDS = {
        "asset_id",
        "symbol",
        "asset_type",
        "price",
        "currency",
        "timestamp",
        "fetched_at",
        "source",
    }

    def __init__(self, table):
        self.table = table

    @staticmethod
    def _validate_timestamp(value, field_name):
        if not isinstance(value, str):
            raise ValueError(f"{field_name} must be a string")

        try:
            parsed = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )
        except ValueError:
            raise ValueError(f"Invalid {field_name}") from None

        if parsed.tzinfo is None:
            raise ValueError(
                f"{field_name} must include timezone"
            )

        utc_time = parsed.astimezone(timezone.utc)

        return utc_time.strftime("%Y-%m-%dT%H:%M:%S.%fZ")

    @staticmethod
    def _validate_price(value):
        try:
            price = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("Invalid price") from None

        if not price.is_finite() or price <= 0:
            raise ValueError("Price must be positive and finite")

        return price

    def _validate_item(self, item):
        if not isinstance(item, dict):
            raise ValueError("Price item must be a dictionary")

        missing = self.REQUIRED_FIELDS - item.keys()
        if missing:
            raise ValueError(
                f"Missing required fields: {sorted(missing)}"
            )

        string_fields = (
            "asset_id",
            "symbol",
            "asset_type",
            "currency",
            "source",
        )

        if not all(
            isinstance(item[field], str) and item[field].strip()
            for field in string_fields
        ):
            raise ValueError("Invalid string field")

        if item["asset_type"] not in {"stock", "crypto"}:
            raise ValueError("Unsupported asset type")

        if item["currency"] != "USD":
            raise ValueError("LatestPrices currency must be USD")

        price = self._validate_price(item["price"])

        validated_item = dict(item)
        validated_item["price"] = price
        validated_item["timestamp"] = self._validate_timestamp(
            item["timestamp"], "timestamp"
        )
        validated_item["fetched_at"] = self._validate_timestamp(
            item["fetched_at"], "fetched_at"
        )

        return validated_item

    def save_price(self, item):
        validated_item = self._validate_item(item)

        try:
            self.table.put_item(
                Item=validated_item,
                ConditionExpression=(
                    Attr("timestamp").not_exists()
                    | Attr("timestamp").lt(
                        validated_item["timestamp"]
                    )
                ),
            )
            return True

        except self.table.meta.client.exceptions.ConditionalCheckFailedException:
            return False

    def get_price(self, asset_id):
        if not isinstance(asset_id, str) or not asset_id.strip():
            raise ValueError("Invalid asset_id")

        response = self.table.get_item(
            Key={"asset_id": asset_id}
        )

        item = response.get("Item")
        if item is None:
            return None

        validated_item = self._validate_item(item)
        if validated_item["asset_id"] != asset_id:
            raise ValueError("LatestPrices asset_id does not match requested key")

        return validated_item
