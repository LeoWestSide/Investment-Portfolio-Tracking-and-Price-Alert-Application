from datetime import datetime, timedelta, timezone
from dataclasses import replace
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError

from backend.portfolio.exceptions import (
    MarketDataUnavailableError,
    MarketPriceError,
    ValidationError,
)
from backend.portfolio.lambda_handlers import (
    _error_category,
    _latest_prices_table_reference,
    _scheduled_time,
    lambda_handler,
    snapshot_lambda_handler,
)
from backend.portfolio.models import Holding, PortfolioAccount
from backend.portfolio.snapshots import (
    InMemorySnapshotRepository,
    SnapshotAlreadyExists,
)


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


def test_scheduled_snapshot_continues_after_ineligible_portfolios(monkeypatch):
    import backend.portfolio.lambda_handlers as module

    class MixedProvider:
        def get_record(self, asset_id):
            if asset_id == "stock:MISSING":
                raise KeyError(asset_id)
            if asset_id == "stock:STALE":
                raise MarketPriceError("stale")
            return Provider().get_record("stock:AAPL")

    accounts = [
        account({"stock:MISSING": Holding("stock:MISSING", Decimal("1"), Decimal("1"), Decimal("1"), "USD")}),
        account({"stock:STALE": Holding("stock:STALE", Decimal("1"), Decimal("1"), Decimal("1"), "USD")}),
        account({"stock:AAPL": Holding("stock:AAPL", Decimal("1"), Decimal("1"), Decimal("1"), "USD")}),
        account(holdings={}),
    ]
    snapshots = InMemorySnapshotRepository()
    monkeypatch.setattr(module, "_snapshot_dependencies", (
        Repository(accounts), snapshots, MixedProvider(),
    ))

    result = snapshot_lambda_handler({"time": SCHEDULED}, None)

    assert result["outcomes"] == {"created": 1, "already_exists": 0, "skipped": 3}
    assert len(snapshots.list("p1")) == 1


@pytest.mark.parametrize(
    ("timestamp", "expected"),
    [
        (SCHEDULED, NOW),
        ("2026-12-18T12:00:00.250000Z", datetime(2026, 12, 18, 12, 0, 0, 250000, tzinfo=timezone.utc)),
    ],
)
def test_scheduled_time_parses_utc_iso_timestamps(timestamp, expected):
    assert _scheduled_time({"time": timestamp}) == expected


@pytest.mark.parametrize("timestamp", ["yesterday", "2026-12-18T12:00:00+07:00"])
def test_scheduled_time_rejects_malformed_or_non_utc_values(timestamp):
    with pytest.raises(ValueError):
        _scheduled_time({"time": timestamp})


def test_scheduled_snapshot_skips_future_quotes_and_counts_duplicate_writes(monkeypatch):
    import backend.portfolio.lambda_handlers as module

    future = NOW + timedelta(minutes=1)

    class FutureProvider:
        def get_record(self, asset_id):
            return SimpleNamespace(
                price=Decimal("120"), currency="USD", timestamp=future,
                fetched_at=future,
            )

    class DuplicateSnapshotRepository:
        def add(self, snapshot):
            raise SnapshotAlreadyExists("already stored")

    # The future-price portfolio is skipped, while a duplicate insert is counted
    # as an idempotent outcome rather than aborting the invocation.
    monkeypatch.setattr(module, "_snapshot_dependencies", (
        Repository([account()]), DuplicateSnapshotRepository(), FutureProvider(),
    ))
    result = snapshot_lambda_handler({"time": SCHEDULED}, None)
    assert result["outcomes"] == {"created": 0, "already_exists": 0, "skipped": 1}

    class ConditionalFailureRepository:
        def add(self, snapshot):
            raise ClientError(
                {"Error": {"Code": "ConditionalCheckFailedException", "Message": "duplicate"}},
                "PutItem",
            )

    monkeypatch.setattr(module, "_snapshot_dependencies", (
        Repository([account()]), ConditionalFailureRepository(), Provider(),
    ))
    duplicate = snapshot_lambda_handler({"time": SCHEDULED}, None)
    assert duplicate["outcomes"] == {"created": 0, "already_exists": 1, "skipped": 0}


def test_scheduled_snapshot_skips_invalid_portfolio_currency_and_propagates_storage_errors(monkeypatch):
    import backend.portfolio.lambda_handlers as module

    monkeypatch.setattr(module, "_snapshot_dependencies", (
        Repository([replace(account(), currency="US")]),
        InMemorySnapshotRepository(),
        Provider(),
    ))
    invalid = snapshot_lambda_handler({"time": SCHEDULED}, None)
    assert invalid["outcomes"] == {"created": 0, "already_exists": 0, "skipped": 1}

    class UnavailableSnapshotRepository:
        def add(self, snapshot):
            raise ClientError(
                {"Error": {"Code": "AccessDeniedException", "Message": "denied"}},
                "PutItem",
            )

    monkeypatch.setattr(module, "_snapshot_dependencies", (
        Repository([account()]), UnavailableSnapshotRepository(), Provider(),
    ))
    with pytest.raises(ClientError):
        snapshot_lambda_handler({"time": SCHEDULED}, None)


def test_api_lambda_initializes_once_and_logs_only_route_root(monkeypatch):
    import backend.portfolio.lambda_handlers as module

    built = Mock(return_value=lambda event, context: {"statusCode": 403, "body": "{}"})
    logged = Mock()
    monkeypatch.setattr(module, "_api_handler", None)
    monkeypatch.setattr(module, "_build_api_handler", built)
    monkeypatch.setattr(module.logger, "info", logged)
    event = {
        "httpMethod": "GET",
        "path": "/prod/portfolios/private-portfolio-id",
        "requestContext": {"requestId": "request-1"},
        "body": "sensitive-request-body",
    }

    first = lambda_handler(event, None)
    second = lambda_handler(event, None)

    assert first["statusCode"] == second["statusCode"] == 403
    built.assert_called_once_with()
    logged.assert_called()
    log_entry = logged.call_args.args[0]
    assert '"operation":"GET /prod"' in log_entry or '"operation":"GET /portfolios"' in log_entry
    assert "private-portfolio-id" not in log_entry
    assert "sensitive-request-body" not in log_entry


@pytest.mark.parametrize(
    ("status", "category"),
    [(200, None), (400, "validation"), (401, "authorization"),
     (403, "authorization"), (409, "conflict"), (503, "dependency"),
     (500, "server")],
)
def test_api_log_error_category_matches_response_status(status, category):
    assert _error_category(status) == category


def test_latest_prices_table_reference_accepts_name_or_arn_and_checks_arn_region(monkeypatch):
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("LATEST_PRICES_TABLE", "LatestPrices")
    monkeypatch.delenv("LATEST_PRICES_TABLE_ARN", raising=False)
    assert _latest_prices_table_reference() == "LatestPrices"

    table_arn = f"arn:aws:dynamodb:us-east-1:{'0' * 12}:table/LatestPrices"
    monkeypatch.setenv("LATEST_PRICES_TABLE_ARN", table_arn)
    assert _latest_prices_table_reference() == table_arn

    monkeypatch.setenv(
        "LATEST_PRICES_TABLE_ARN",
        f"arn:aws:dynamodb:us-west-2:{'0' * 12}:table/LatestPrices",
    )
    with pytest.raises(ValidationError, match="region does not match"):
        _latest_prices_table_reference()


def test_snapshot_lambda_propagates_latest_prices_access_failure_for_retry(monkeypatch):
    import backend.portfolio.lambda_handlers as module

    class UnavailableProvider:
        def get_record(self, asset_id):
            raise MarketDataUnavailableError(
                "LatestPrices read access is not authorized",
                reason="access_denied",
            )

    monkeypatch.setattr(module, "_snapshot_dependencies", (
        Repository([account()]), InMemorySnapshotRepository(), UnavailableProvider(),
    ))

    with pytest.raises(MarketDataUnavailableError) as error:
        snapshot_lambda_handler({"time": SCHEDULED}, None)

    assert error.value.reason == "access_denied"

