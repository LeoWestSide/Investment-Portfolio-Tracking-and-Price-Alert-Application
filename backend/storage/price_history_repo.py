import json
from datetime import datetime, timezone
from decimal import Decimal


class PriceHistoryRepository:
    def __init__(self, s3_client, bucket_name):
        if not bucket_name or not bucket_name.strip():
            raise ValueError("S3 bucket name is required")

        self.s3 = s3_client
        self.bucket_name = bucket_name

    @staticmethod
    def _json_default(value):
        if isinstance(value, Decimal):
            return str(value)

        raise TypeError(
            f"Unsupported JSON type: {type(value).__name__}"
        )

    @staticmethod
    def _validate_asset_id(asset_id):
        if not isinstance(asset_id, str) or not asset_id.strip():
            raise ValueError("Invalid asset_id")

        if "/" in asset_id or "\\" in asset_id:
            raise ValueError("Invalid asset_id")

        return asset_id.strip()

    def save_history(self, asset_id, candles):
        asset_id = self._validate_asset_id(asset_id)

        if not isinstance(candles, list) or not candles:
            raise ValueError("Candles must be a non-empty list")

        now = datetime.now(timezone.utc)
        date_path = now.strftime("%Y/%m/%d")

        object_key = (
            f"price-history/{asset_id}/{date_path}/"
            f"{now.strftime('%H%M%S%f')}.json"
        )

        payload = {
            "asset_id": asset_id,
            "stored_at": now.isoformat(),
            "candles": candles
        }

        body = json.dumps(
            payload,
            default=self._json_default,
            ensure_ascii=False
        )

        self.s3.put_object(
            Bucket=self.bucket_name,
            Key=object_key,
            Body=body.encode("utf-8"),
            ContentType="application/json"
        )

        return object_key
