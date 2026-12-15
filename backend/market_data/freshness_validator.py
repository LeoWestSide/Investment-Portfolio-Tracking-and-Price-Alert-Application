
from datetime import datetime, timezone


class MarketDataFreshness:
    CRYPTO_MAX_AGE_SECONDS = 300
    STOCK_MAX_AGE_SECONDS = 900

    @staticmethod
    def _parse_timestamp(value):
        try:
            parsed = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )
        except (ValueError, AttributeError):
            raise ValueError("Invalid market timestamp") from None

        if parsed.tzinfo is None:
            raise ValueError("Market timestamp must include timezone")

        return parsed.astimezone(timezone.utc)

    @classmethod
    def evaluate(
        cls,
        asset_type,
        timestamp,
        market_is_open=True,
        now=None
    ):
        if asset_type not in {"crypto", "stock"}:
            raise ValueError("Unsupported asset type")

        market_timestamp = cls._parse_timestamp(timestamp)

        current_time = now or datetime.now(timezone.utc)

        if current_time.tzinfo is None:
            raise ValueError("Current time must include timezone")

        current_time = current_time.astimezone(timezone.utc)

        age = (current_time - market_timestamp).total_seconds()

        if age < 0:
            raise ValueError("Market timestamp is in the future")

        if asset_type == "stock" and not market_is_open:
            return {
                "is_fresh": False,
                "can_trigger_alert": False,
                "reason": "market_closed",
                "age_seconds": age
            }

        max_age = (
            cls.CRYPTO_MAX_AGE_SECONDS
            if asset_type == "crypto"
            else cls.STOCK_MAX_AGE_SECONDS
        )

        is_fresh = age <= max_age

        return {
            "is_fresh": is_fresh,
            "can_trigger_alert": is_fresh,
            "reason": "fresh" if is_fresh else "stale",
            "age_seconds": age
        }
