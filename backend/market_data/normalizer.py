from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation


class MarketDataNormalizer:
    """
    Normalize market data into the LatestPrices data contract.
    """

    @staticmethod
    def normalize(
        asset_id,
        symbol,
        asset_type,
        provider_data
    ):
        if asset_type not in {"stock", "crypto"}:
            raise ValueError("Unsupported asset type")

        if not asset_id or not symbol:
            raise ValueError("Asset ID and symbol are required")

        try:
            price = Decimal(str(provider_data["price"]))
        except (KeyError, InvalidOperation, TypeError, ValueError):
            raise ValueError("Invalid market price") from None

        if not price.is_finite() or price <= 0:
            raise ValueError("Market price must be positive and finite")

        timestamp = provider_data.get("timestamp")
        fetched_at = provider_data.get("fetched_at")

        if not timestamp:
            raise ValueError("Market timestamp is required")

        if not fetched_at:
            raise ValueError("Fetch timestamp is required")

        timestamp = MarketDataNormalizer._to_utc(timestamp)
        fetched_at = MarketDataNormalizer._to_utc(fetched_at)

        source = provider_data.get("source")

        if not source:
            raise ValueError("Data source is required")

        currency = provider_data.get("currency")

        if not currency:
            raise ValueError("Currency is required")

        return {
            "asset_id": asset_id,
            "symbol": symbol.upper(),
            "asset_type": asset_type,
            "price": price,
            "currency": currency.upper(),
            "timestamp": timestamp,
            "fetched_at": fetched_at,
            "source": source
        }

    @staticmethod
    def _to_utc(value):
        try:
            parsed = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )
        except (ValueError, AttributeError):
            raise ValueError("Invalid timestamp format") from None

        if parsed.tzinfo is None:
            raise ValueError("Timestamp must include timezone")

        return parsed.astimezone(timezone.utc).isoformat()