from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

from backend.portfolio.lambda_handlers import snapshot_lambda_handler
from backend.portfolio.models import Holding, PortfolioAccount
from backend.portfolio.snapshots import InMemorySnapshotRepository


SCHEDULED = "2026-12-18T12:00:00Z"
NOW = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)


class Repository:
    def __init__(self, accounts):
        self.accounts = accounts

    def list_portfolios(self):
        return self.accounts


class Provider:
    def get_record(self, asset_id):
        assert asset_id == "stock:AAPL"
        return SimpleNamespace(
            price=Decimal("120"), currency="USD", timestamp=NOW,
            fetched_at=NOW,
        )


def account(holdings=None):
    return PortfolioAccount(
        portfolio_id="p1", name="Test", currency="USD",
        cash_balance=Decimal("0"), holdings=holdings if holdings is not None else {
            "stock:AAPL": Holding(
                "stock:AAPL", Decimal("10"), Decimal("1000"),
                Decimal("100"), "USD",
            )
        }, version=1, owner_id="alice",
    )


def test_scheduled_snapshot_is_idempotent_for_same_event_time(monkeypatch):
    import backend.portfolio.lambda_handlers as module

    snapshots = InMemorySnapshotRepository()
    monkeypatch.setattr(module, "_snapshot_dependencies", (
        Repository([account()]), snapshots, Provider(),
    ))
    event = {"time": SCHEDULED}
    first = snapshot_lambda_handler(event, SimpleNamespace(aws_request_id="req-1"))
    second = snapshot_lambda_handler(event, SimpleNamespace(aws_request_id="req-2"))
    assert first["outcomes"] == {"created": 1, "already_exists": 0, "skipped": 0}
    assert second["outcomes"] == {"created": 0, "already_exists": 1, "skipped": 0}
    saved = snapshots.list("p1")
    assert len(saved) == 1
    assert saved[0].total_value == Decimal("1200")
    assert saved[0].timestamp == NOW


def test_scheduled_snapshot_skips_empty_portfolios(monkeypatch):
    import backend.portfolio.lambda_handlers as module

    snapshots = InMemorySnapshotRepository()
    monkeypatch.setattr(module, "_snapshot_dependencies", (
        Repository([account(holdings={})]), snapshots, Provider(),
    ))
    result = snapshot_lambda_handler({"time": SCHEDULED}, None)
    assert result["outcomes"] == {"created": 0, "already_exists": 0, "skipped": 1}

