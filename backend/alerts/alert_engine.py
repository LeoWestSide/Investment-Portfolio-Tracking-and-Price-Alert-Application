
from decimal import Decimal, InvalidOperation

from backend.market_data.freshness_validator import (
    MarketDataFreshness,
)


class AlertEngine:
    OPERATORS = {"GT", "GTE", "LT", "LTE"}
    ALERT_TYPES = {"ONE_TIME", "REPEATING"}

    @staticmethod
    def _to_decimal(value, field_name):
        try:
            result = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError(f"Invalid {field_name}") from None

        if not result.is_finite() or result <= 0:
            raise ValueError(
                f"{field_name} must be positive and finite"
            )

        return result

    @classmethod
    def evaluate_condition(cls, price, threshold, operator):
        price = cls._to_decimal(price, "price")
        threshold = cls._to_decimal(threshold, "threshold")

        if operator not in cls.OPERATORS:
            raise ValueError("Unsupported operator")

        if operator == "GT":
            return price > threshold

        if operator == "GTE":
            return price >= threshold

        if operator == "LT":
            return price < threshold

        if operator == "LTE":
            return price <= threshold

    @classmethod
    def evaluate_rule(
        cls,
        rule,
        quote,
        previous_condition_met=False,
        market_is_open=True,
        now=None,
    ):
        if not isinstance(rule, dict):
            raise ValueError("Rule must be a dictionary")

        if not isinstance(quote, dict):
            raise ValueError("Quote must be a dictionary")

        if not isinstance(previous_condition_met, bool):
            raise ValueError("Invalid previous_condition_met")



        required_rule_fields = {
            "alert_id",
            "asset_id",
            "asset_type",
            "alert_type",
            "operator",
            "threshold",
            "currency",
            "enabled",
            "status",
        }

        required_quote_fields = {
            "asset_id",
            "asset_type",
            "price",
            "currency",
            "timestamp",
        }

        missing_rule = required_rule_fields - rule.keys()
        missing_quote = required_quote_fields - quote.keys()

        if missing_rule:
            raise ValueError(
                f"Missing rule fields: {sorted(missing_rule)}"
            )
        if not isinstance(rule["enabled"], bool):
            raise ValueError("Invalid enabled value")

        VALID_STATUSES = {
    "ACTIVE",
    "TRIGGERED",
    "DISABLED",
    "ERROR",
    "DELETED",
}

        if rule["status"] not in VALID_STATUSES:
            raise ValueError("Invalid rule status")

        if rule["enabled"] is False:
            return {
        "eligible": False,
        "reason": "rule_disabled",
        "current_condition": None,
        "trigger_edge": False,
    }

        if rule["status"] != "ACTIVE":
            return {
        "eligible": False,
        "reason": "rule_not_active",
        "current_condition": None,
        "trigger_edge": False,
    }

        if missing_quote:
            return {
                "eligible": False,
                "reason": "missing_quote_fields",
                "current_condition": None,
                "trigger_edge": False,
            }

        if rule["alert_type"] not in cls.ALERT_TYPES:
            raise ValueError("Unsupported alert_type")

        if rule["asset_type"] not in {"stock", "crypto"}:
            raise ValueError("Unsupported asset_type")

        if rule["operator"] not in cls.OPERATORS:
            raise ValueError("Unsupported operator")

        if rule["asset_id"] != quote["asset_id"]:
            return {
                "eligible": False,
                "reason": "asset_mismatch",
                "current_condition": None,
                "trigger_edge": False,
            }

        if rule["asset_type"] != quote["asset_type"]:
            return {
                "eligible": False,
                "reason": "asset_type_mismatch",
                "current_condition": None,
                "trigger_edge": False,
            }

        if rule["currency"] != quote["currency"]:
            return {
                "eligible": False,
                "reason": "currency_mismatch",
                "current_condition": None,
                "trigger_edge": False,
            }

        fetched_at = quote.get("fetched_at")
        if fetched_at is not None:
            record_freshness = MarketDataFreshness.evaluate(
                asset_type=quote["asset_type"],
                timestamp=fetched_at,
                market_is_open=True,
                now=now,
            )
            if not record_freshness["can_trigger_alert"]:
                return {
                    "eligible": False,
                    "reason": "stale",
                    "current_condition": None,
                    "trigger_edge": False,
                }

        freshness = MarketDataFreshness.evaluate(
            asset_type=quote["asset_type"],
            timestamp=quote["timestamp"],
            market_is_open=market_is_open,
            now=now,
        )

        if not freshness["can_trigger_alert"]:
            return {
                "eligible": False,
                "reason": freshness["reason"],
                "current_condition": None,
                "trigger_edge": False,
            }

        price = cls._to_decimal(quote["price"], "price")
        threshold = cls._to_decimal(
            rule["threshold"],
            "threshold",
        )

        current_condition = cls.evaluate_condition(
            price,
            threshold,
            rule["operator"],
        )

        trigger_edge = (
            current_condition and not previous_condition_met
        )

        return {
            "eligible": True,
            "reason": "evaluated",
            "price": price,
            "threshold": threshold,
            "current_condition": current_condition,
            "previous_condition": previous_condition_met,
            "trigger_edge": trigger_edge,
            "alert_type": rule["alert_type"],
            "alert_id": rule["alert_id"],
        }
