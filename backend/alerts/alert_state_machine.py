
from datetime import datetime, timezone
from decimal import Decimal


class AlertStateMachine:
    VALID_STATUSES = {
        "ACTIVE",
        "TRIGGERED",
        "DISABLED",
        "ERROR",
        "DELETED",
    }

    VALID_ALERT_TYPES = {
        "ONE_TIME",
        "REPEATING",
    }

    @staticmethod
    def _validate_datetime(value, field_name):
        if isinstance(value, str):
            try:
                value = datetime.fromisoformat(
                    value.replace("Z", "+00:00")
                )
            except ValueError:
                raise ValueError(
                    f"Invalid {field_name}"
                ) from None

        if not isinstance(value, datetime):
            raise ValueError(f"Invalid {field_name}")

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                f"{field_name} must include timezone"
            )

        return value

    @staticmethod
    def _validate_cooldown(value):
        if isinstance(value, bool):
            raise ValueError("Invalid cooldown_seconds")

        if isinstance(value, int):
            if value < 0:
                raise ValueError("Invalid cooldown_seconds")
            return value

        if isinstance(value, Decimal):
            if (
                not value.is_finite()
                or value < 0
                or value != value.to_integral_value()
            ):
                raise ValueError("Invalid cooldown_seconds")

            return int(value)

        raise ValueError("Invalid cooldown_seconds")

    @classmethod
    def transition(
        cls,
        rule,
        current_condition,
        now=None,
    ):
        if not isinstance(rule, dict):
            raise ValueError("Rule must be a dictionary")

        if not isinstance(current_condition, bool):
            raise ValueError("Invalid current_condition")

        required_fields = {
            "alert_id",
            "alert_type",
            "status",
            "enabled",
            "condition_met",
            "cooldown_seconds",
            "last_triggered_at",
        }

        missing = required_fields - rule.keys()

        if missing:
            raise ValueError(
                f"Missing rule fields: {sorted(missing)}"
            )

        if (
            not isinstance(rule["alert_type"], str)
            or rule["alert_type"] not in cls.VALID_ALERT_TYPES
        ):
            raise ValueError("Invalid alert_type")

        if (
            not isinstance(rule["status"], str)
            or rule["status"] not in cls.VALID_STATUSES
        ):
            raise ValueError("Invalid status")

        if not isinstance(rule["enabled"], bool):
            raise ValueError("Invalid enabled")

        if not isinstance(rule["condition_met"], bool):
            raise ValueError("Invalid condition_met")

        cooldown_seconds = cls._validate_cooldown(
            rule["cooldown_seconds"]
        )

        if now is None:
            now = datetime.now(timezone.utc)

        now = cls._validate_datetime(now, "now")
        last_triggered_at = rule["last_triggered_at"]

        if last_triggered_at is not None:
            last_triggered_at = cls._validate_datetime(
                last_triggered_at,
                "last_triggered_at",
            )

            if last_triggered_at > now:
                raise ValueError(
                    "last_triggered_at cannot be in the future"
                )

        result = {
            "eligible": False,
            "should_trigger": False,
            "reason": None,
            "updates": {},
        }

        if not rule["enabled"]:
            result["reason"] = "rule_disabled"
            return result

        if rule["status"] != "ACTIVE":
            result["reason"] = "rule_not_active"
            return result

        previous_condition = rule["condition_met"]

        result["updates"]["condition_met"] = current_condition
        result["updates"]["last_evaluated_at"] = now.isoformat()

        trigger_edge = (
            current_condition and not previous_condition
        )

        if not trigger_edge:
            result["eligible"] = True
            result["reason"] = "condition_unchanged"
            return result

        if rule["alert_type"] == "ONE_TIME":
            result["eligible"] = True
            result["should_trigger"] = True
            result["reason"] = "triggered"

            result["updates"]["enabled"] = False
            result["updates"]["status"] = "TRIGGERED"
            result["updates"]["last_triggered_at"] = (
                now.isoformat()
            )

            return result

        if last_triggered_at is not None:
            elapsed = (
                now - last_triggered_at
            ).total_seconds()

            if elapsed < cooldown_seconds:
                result["eligible"] = True
                result["reason"] = "cooldown_active"
                return result

        result["eligible"] = True
        result["should_trigger"] = True
        result["reason"] = "triggered"

        result["updates"]["last_triggered_at"] = (
            now.isoformat()
        )

        return result
