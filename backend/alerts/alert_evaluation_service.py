from datetime import datetime, timezone
from uuid import uuid4
from backend.alerts.alert_engine import AlertEngine
from backend.alerts.alert_state_machine import AlertStateMachine


class AlertEvaluationService:

    def __init__(
        self,
        rules_repo,
        prices_repo,
        history_repo,
    ):
        if rules_repo is None:
            raise ValueError("rules_repo is required")

        if prices_repo is None:
            raise ValueError("prices_repo is required")

        if history_repo is None:
            raise ValueError("history_repo is required")

        self.rules_repo = rules_repo
        self.prices_repo = prices_repo
        self.history_repo = history_repo

    @staticmethod
    def _validate_id(value, field_name):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Invalid {field_name}")

    @staticmethod
    def _validate_now(now):
        if not isinstance(now, datetime):
            raise ValueError("Invalid now")

        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("now must be timezone-aware")

    @staticmethod
    def _validate_market_status(market_is_open):
        if not isinstance(market_is_open, bool):
            raise ValueError("Invalid market_is_open")
    
    def _get_rule(self, alert_id, owner_id):
        self._validate_id(alert_id, "alert_id")
        self._validate_id(owner_id, "owner_id")

        rule = self.rules_repo.get_rule(alert_id)

        if rule is None:
            return None

        if not isinstance(rule, dict):
            raise ValueError("Invalid rule returned by repository")

        if rule.get("owner_id") != owner_id:
            return None

        return rule

    def _get_quote(self, asset_id):
        self._validate_id(asset_id, "asset_id")

        quote = self.prices_repo.get_price(asset_id)

        if quote is None:
            return None

        if not isinstance(quote, dict):
            raise ValueError("Invalid quote returned by repository")

        required_fields = {
            "asset_id",
            "asset_type",
            "price",
            "currency",
            "timestamp",
        }

        missing = required_fields - quote.keys()

        if missing:
            raise ValueError(
                f"Missing quote fields: {sorted(missing)}"
            )

        if quote["asset_id"] != asset_id:
            raise ValueError("Quote asset_id mismatch")

        return quote

    def _evaluate(
        self,
        rule,
        quote,
        market_is_open,
        now,
    ):
        engine_result = AlertEngine.evaluate_rule(
            rule=rule,
            quote=quote,
            previous_condition_met=rule["condition_met"],
            market_is_open=market_is_open,
            now=now,
        )

        if not engine_result["eligible"]:
            return {
                "eligible": False,
                "should_trigger": False,
                "reason": engine_result["reason"],
                "updates": {},
            }

        state_result = AlertStateMachine.transition(
            rule=rule,
            current_condition=engine_result["current_condition"],
            now=now,
        )

        return {
            "eligible": state_result["eligible"],
            "should_trigger": state_result["should_trigger"],
            "reason": state_result["reason"],
            "updates": state_result["updates"],
            "engine_result": engine_result,
        }

    def _update_rule(self, rule, updates):
        if not updates:
            return rule

        updated_rule = self.rules_repo.update_rule(
            alert_id=rule["alert_id"],
            owner_id=rule["owner_id"],
            updates=updates,
            expected_version=rule["version"],
        )

        if updated_rule is None:
            return None

        return updated_rule

    def _create_history_event(self, rule, quote, now):
        return {
        "alert_id": rule["alert_id"],
        "event_id": str(uuid4()),
        "owner_id": rule["owner_id"],
        "asset_id": rule["asset_id"],
        "asset_symbol": rule["asset_symbol"],
        "operator": rule["operator"],
        "price": quote["price"],
        "threshold": rule["threshold"],
        "currency": rule["currency"],
        "triggered_at": now.isoformat(),
        "notification_status": "PENDING",
    }

    def evaluate_alert(
        self,
        alert_id,
        owner_id,
        market_is_open=True,
        now=None,
    ):
        if now is None:
            now = datetime.now(timezone.utc)

        self._validate_now(now)
        self._validate_market_status(market_is_open)

        rule = self._get_rule(alert_id, owner_id)

        if rule is None:
            return {
                "success": False,
                "reason": "rule_not_found",
            }

        quote = self._get_quote(rule["asset_id"])

        if quote is None:
            return {
                "success": False,
                "reason": "quote_not_found",
            }

        evaluation = self._evaluate(
            rule=rule,
            quote=quote,
            market_is_open=market_is_open,
            now=now,
        )

        if not evaluation["eligible"]:
            return {
                "success": True,
                "eligible": False,
                "should_trigger": False,
                "reason": evaluation["reason"],
            }

        if evaluation["should_trigger"]:
            event = self._create_history_event(
                rule=rule,
                quote=quote,
                now=now,
            )

            transaction_success = self.rules_repo.transact_trigger(
                alert_id=rule["alert_id"],
                owner_id=owner_id,
                updates=evaluation["updates"],
                expected_version=rule["version"],
                event=event,
                history_repo=self.history_repo,
            )

            if not transaction_success:
                return {
                    "success": False,
                    "reason": "concurrent_update_or_transaction_failed",
                }

            updated_rule = {
                **rule,
                **evaluation["updates"],
                "version": rule["version"] + 1,
            }

        else:
            updated_rule = self._update_rule(
                rule=rule,
                updates=evaluation["updates"],
            )

            if updated_rule is None:
                return {
                    "success": False,
                    "reason": "concurrent_update",
                }

        return {
            "success": True,
            "eligible": True,
            "should_trigger": evaluation["should_trigger"],
            "reason": evaluation["reason"],
            "rule": updated_rule,
        }


    def evaluate_active_rules(self, now=None, limit=100):
        if now is None:
            now = datetime.now(timezone.utc)

        self._validate_now(now)

        if (
            not isinstance(limit, int)
            or isinstance(limit, bool)
            or limit < 1
        ):
            raise ValueError("Invalid limit")

        rules = self.rules_repo.list_active_rules(limit=limit)

        results = {
            "total": len(rules),
            "successful": 0,
            "failed": 0,
            "triggered": 0,
            "skipped": 0,
            "details": [],
        }

        for rule in rules:
            try:
                if not isinstance(rule, dict):
                    raise ValueError("Invalid rule returned by repository")

                asset_type = rule.get("asset_type")

                if asset_type == "crypto":
                    market_is_open = True
                elif asset_type == "stock":
                    market_is_open = False
                else:
                    raise ValueError("Unsupported asset_type")

                result = self.evaluate_alert(
                    alert_id=rule["alert_id"],
                    owner_id=rule["owner_id"],
                    market_is_open=market_is_open,
                    now=now,
                )

                if result["success"]:
                    if result.get("eligible") is False:
                        results["skipped"] += 1
                    else:
                        results["successful"] += 1

                    if result.get("should_trigger"):
                        results["triggered"] += 1
                else:
                    results["failed"] += 1

                results["details"].append({
                    "alert_id": rule.get("alert_id"),
                    **result,
                })

            except Exception as exc:
                results["failed"] += 1
                results["details"].append({
                    "alert_id": rule.get("alert_id")
                    if isinstance(rule, dict)
                    else None,
                    "success": False,
                    "reason": "evaluation_error",
                    "error_type": type(exc).__name__,
                })

        return results
