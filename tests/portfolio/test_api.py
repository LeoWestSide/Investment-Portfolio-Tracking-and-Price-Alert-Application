import base64
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from backend.portfolio.accounts import InMemoryPortfolioAccountRepository
from backend.portfolio.exceptions import ConcurrentPortfolioUpdate
from backend.portfolio.models import Transaction
from backend.portfolio.service import PortfolioService
from backend.portfolio.api import handler


NOW = datetime(2026, 12, 11, tzinfo=timezone.utc)


def event(method, path, *, owner="alice", body=None):
    return {
        "httpMethod": method,
        "path": path,
        "requestContext": {"authorizer": {"claims": {"sub": owner}}} if owner else {},
        "body": json.dumps(body) if body is not None else None,
    }


def decoded(response):
    return json.loads(response["body"]) if response["body"] else None


def app():
    service = PortfolioService(InMemoryPortfolioAccountRepository())
    return handler(service, clock=lambda: NOW), service


def test_portfolio_api_requires_authorizer_and_implements_owned_crud():
    api, _ = app()
    assert api(event("GET", "/portfolios", owner=None))["statusCode"] == 401
    created = api(event("POST", "/portfolios", body={
        "portfolio_id": "p1", "name": "Retirement", "initial_cash": 1000,
    }))
    assert created["statusCode"] == 201
    account = decoded(created)
    assert account["owner_id"] == "alice"
    assert account["cash_balance"] == "1000"
    assert api(event("POST", "/portfolios", body={
        "portfolio_id": "p2", "name": "Injected", "owner_id": "bob",
    }))["statusCode"] == 400

    assert [row["portfolio_id"] for row in decoded(api(event("GET", "/portfolios")))] == ["p1"]
    assert api(event("PATCH", "/portfolios/p1", owner="bob", body={"name": "Stolen"}))["statusCode"] == 403
    assert api(event("GET", "/portfolios/p1/transactions", owner="bob"))["statusCode"] == 403
    renamed = api(event("PATCH", "/portfolios/p1", body={"name": "Long term"}))
    assert renamed["statusCode"] == 200
    assert decoded(renamed)["name"] == "Long term"
    assert api(event("DELETE", "/portfolios/missing"))["statusCode"] == 404
    assert api(event("DELETE", "/portfolios/p1"))["statusCode"] == 204


def test_every_portfolio_subroute_fails_closed_for_a_different_principal():
    api, _ = app()
    created = api(event("POST", "/portfolios", body={
        "portfolio_id": "private-p1", "name": "Private", "initial_cash": 100,
    }))
    assert created["statusCode"] == 201

    for method, path, body in (
        ("PATCH", "/portfolios/private-p1", {"name": "Stolen"}),
        ("DELETE", "/portfolios/private-p1", None),
        ("GET", "/portfolios/private-p1/transactions", None),
        ("GET", "/portfolios/private-p1/pnl", None),
        ("GET", "/portfolios/private-p1/performance", None),
    ):
        response = api(event(method, path, owner="mallory", body=body))
        assert response["statusCode"] == 403, (method, path, response)
        assert "private-p1" not in response["body"]

    trade = event("POST", "/transactions", owner="mallory", body={
        "portfolio_id": "private-p1", "transaction_id": "unauthorized-trade",
        "asset_id": "stock:AAPL", "transaction_type": "BUY",
        "quantity": "1", "unit_price": "10",
    })
    assert api(trade)["statusCode"] == 403


def test_transaction_api_validates_and_maps_duplicate_oversell_and_unknown_routes():
    api, _ = app()
    api(event("POST", "/portfolios", body={
        "portfolio_id": "p1", "name": "Test", "initial_cash": 100,
    }))
    payload = {
        "portfolio_id": "p1", "transaction_id": "buy-1", "asset_id": "stock:AAPL",
        "transaction_type": "BUY", "quantity": 2, "unit_price": 10,
    }
    result = api(event("POST", "/transactions", body=payload))
    assert result["statusCode"] == 201
    assert decoded(result)["transaction_id"] == "buy-1"
    assert api(event("POST", "/transactions", body=payload))["statusCode"] == 409
    sell = {**payload, "transaction_id": "sell-1", "transaction_type": "SELL", "quantity": 3}
    assert api(event("POST", "/transactions", body=sell))["statusCode"] == 409
    assert api(event("POST", "/transactions", body={**payload, "extra": True}))["statusCode"] == 400
    assert api(event("GET", "/not-a-route"))["statusCode"] == 404
    assert api(event("PUT", "/portfolios"))["statusCode"] == 405


def test_snapshot_performance_endpoint_returns_saved_history_and_pnl_uses_prices():
    api, service = app()
    api(event("POST", "/portfolios", body={
        "portfolio_id": "p1", "name": "Test", "initial_cash": 100,
    }))
    service.create_transaction(Transaction(
        "p1", "seed", "stock:AAPL", "BUY", Decimal("2"), Decimal("10"),
        Decimal("0"), "USD", NOW, NOW,
    ))
    service.create_snapshot("p1", {"stock:AAPL": Decimal("11")}, timestamp=NOW)
    ledger = api(event("GET", "/portfolios/p1/transactions"))
    assert ledger["statusCode"] == 200
    assert len(decoded(ledger)) == 1
    performance = api(event("GET", "/portfolios/p1/performance"))
    assert performance["statusCode"] == 200
    body = decoded(performance)
    assert body["snapshots"][0]["portfolio_id"] == "p1"
    assert body["snapshots"][0]["total_value"] == "22"

    provider = type("Provider", (), {"get_latest_price": lambda self, asset: (Decimal("12"), "USD", NOW)})()
    api = handler(service, price_provider=provider,
                  price_max_age_by_asset={"stock:AAPL": timedelta(minutes=5)},
                  clock=lambda: NOW)
    valuation = api(event("GET", "/portfolios/p1/pnl"))
    assert valuation["statusCode"] == 200
    assert decoded(valuation)["total_asset_market_value"] == "24"


def test_api_maps_transaction_conflict_as_retryable_and_rejects_malformed_json():
    api, service = app()
    api(event("POST", "/portfolios", body={
        "portfolio_id": "p1", "name": "Test", "initial_cash": 100,
    }))
    payload = {"portfolio_id": "p1", "transaction_id": "retry-1", "asset_id": "stock:AAPL",
               "transaction_type": "BUY", "quantity": 1, "unit_price": 10}

    def conflict(_transaction):
        raise ConcurrentPortfolioUpdate("portfolio changed; retry")

    service.create_transaction = conflict
    failed = api(event("POST", "/transactions", body=payload))
    assert failed["statusCode"] == 409
    assert decoded(failed)["retryable"] is True
    malformed = event("POST", "/portfolios", body=None)
    malformed["body"] = "{not valid JSON"
    assert api(malformed)["statusCode"] == 400


def test_transaction_api_accepts_idempotency_header_and_requires_stable_key():
    api, _ = app()
    api(event("POST", "/portfolios", body={
        "portfolio_id": "p1", "name": "Test", "initial_cash": 100,
    }))
    payload = {
        "portfolio_id": "p1", "asset_id": "stock:AAPL",
        "transaction_type": "BUY", "quantity": 1, "unit_price": 10,
    }
    assert api(event("POST", "/transactions", body=payload))["statusCode"] == 400
    request = event("POST", "/transactions", body=payload)
    request["headers"] = {"Idempotency-Key": "client-tx-1"}
    response = api(request)
    assert response["statusCode"] == 201
    assert decoded(response)["transaction_id"] == "client-tx-1"


def test_api_accepts_base64_body_and_resolves_stage_prefixed_encoded_path():
    api, _ = app()
    payload = {"portfolio_id": "p 1", "name": "Base64 portfolio"}
    request = event("POST", "/prod/portfolios")
    request["body"] = base64.b64encode(json.dumps(payload).encode()).decode()
    request["isBase64Encoded"] = True

    created = api(request)
    assert created["statusCode"] == 201

    ledger = api(event("GET", "/prod/portfolios/p%201/transactions"))
    assert ledger["statusCode"] == 200
    assert decoded(ledger) == []


@pytest.mark.parametrize(
    "authorizer",
    [
        {"principalId": "alice"},
        {"owner_id": "alice"},
        {"jwt": {"claims": {"sub": "alice"}}},
    ],
)
def test_api_accepts_supported_authorizer_identity_shapes(authorizer):
    api, _ = app()
    request = event("GET", "/portfolios", owner=None)
    request["requestContext"] = {"authorizer": authorizer}
    assert api(request)["statusCode"] == 200


@pytest.mark.parametrize(
    ("body", "encoded", "expected"),
    [
        ("[]", False, 400),
        ("not-base64", True, 400),
        ("{\"portfolio_id\": \"p1\"}", False, 400),
        ("{\"portfolio_id\": \"p1\", \"name\": \"x\", \"extra\": true}", False, 400),
        ("{\"portfolio_id\": \"p1\", \"name\": \"x\", \"initial_cash\": NaN}", False, 400),
    ],
)
def test_portfolio_creation_rejects_invalid_json_shapes_and_fields(body, encoded, expected):
    api, _ = app()
    request = event("POST", "/portfolios")
    request["body"] = base64.b64encode(body.encode()).decode() if encoded else body
    request["isBase64Encoded"] = encoded
    assert api(request)["statusCode"] == expected


def test_api_pnl_handles_empty_positions_missing_policy_and_stale_price():
    api, service = app()
    api(event("POST", "/portfolios", body={
        "portfolio_id": "p1", "name": "Cash only", "initial_cash": 100,
    }))

    empty_result = decoded(api(event("GET", "/portfolios/p1/pnl")))
    assert empty_result["total_asset_market_value"] == "0"

    service.create_transaction(Transaction(
        "p1", "buy-1", "stock:AAPL", "BUY", Decimal("1"), Decimal("10"),
        Decimal("0"), "USD", NOW, NOW,
    ))
    no_provider = api(event("GET", "/portfolios/p1/pnl"))
    assert no_provider["statusCode"] == 503

    provider = type("Provider", (), {
        "get_latest_price": lambda self, asset: (Decimal("12"), "USD", NOW - timedelta(minutes=6)),
    })()
    stale_api = handler(
        service,
        price_provider=provider,
        price_max_age_by_asset={"stock:AAPL": timedelta(minutes=5)},
        clock=lambda: NOW,
    )
    assert stale_api(event("GET", "/portfolios/p1/pnl"))["statusCode"] == 503


def test_api_returns_204_preflight_and_409_when_deleting_portfolio_with_history(monkeypatch):
    monkeypatch.setenv("CORS_ALLOW_ORIGIN", "https://dashboard.example")
    api, service = app()
    preflight = api(event("OPTIONS", "/portfolios", owner=None))
    assert preflight["statusCode"] == 204
    assert preflight["headers"]["Access-Control-Allow-Origin"] == "https://dashboard.example"
    assert preflight["headers"]["Access-Control-Allow-Methods"] == "GET,POST,PATCH,DELETE,OPTIONS"

    api(event("POST", "/portfolios", body={
        "portfolio_id": "p1", "name": "Has history", "initial_cash": 20,
    }))
    service.create_transaction(Transaction(
        "p1", "buy-1", "stock:AAPL", "BUY", Decimal("1"), Decimal("10"),
        Decimal("0"), "USD", NOW, NOW,
    ))
    assert api(event("DELETE", "/portfolios/p1"))["statusCode"] == 409


def test_api_returns_sanitized_500_for_unexpected_service_failure():
    api, service = app()
    service.create_portfolio("p1", "Test", owner_id="alice")
    service.get_portfolio = lambda _portfolio_id: (_ for _ in ()).throw(RuntimeError("secret backend detail"))

    response = api(event("GET", "/portfolios/p1/transactions"))

    assert response["statusCode"] == 500
    assert "secret backend detail" not in response["body"]
