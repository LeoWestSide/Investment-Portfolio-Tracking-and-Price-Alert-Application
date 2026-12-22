from datetime import datetime, timezone
from decimal import Decimal

import pytest

from backend.portfolio.accounts import InMemoryPortfolioAccountRepository
from backend.portfolio.exceptions import ValidationError
from backend.portfolio.models import Transaction
from backend.portfolio.read_adapter import PortfolioReadAdapter, PortfolioReadDenied
from backend.portfolio.service import PortfolioService


NOW = datetime(2026, 12, 18, tzinfo=timezone.utc)


def test_read_adapter_is_owner_scoped_and_returns_minimal_view():
    repo = InMemoryPortfolioAccountRepository()
    service = PortfolioService(repo)
    service.create_portfolio("p1", "Test", owner_id="alice", initial_cash=Decimal("100"))
    service.create_transaction(Transaction(
        "p1", "buy-1", "stock:AAPL", "BUY", Decimal("2"), Decimal("10"),
        Decimal("0"), "USD", NOW, NOW,
    ))
    adapter = PortfolioReadAdapter(repo)
    portfolio = adapter.get_portfolio(owner_id="alice", portfolio_id="p1")
    assert portfolio.open_asset_ids == ("stock:AAPL",)
    holding = adapter.get_holding(
        owner_id="alice", portfolio_id="p1", asset_id="stock:AAPL"
    )
    assert holding.quantity == Decimal("2")
    assert holding.average_cost is None
    with pytest.raises(PortfolioReadDenied):
        adapter.get_holding(owner_id="bob", portfolio_id="p1", asset_id="stock:AAPL")
    with pytest.raises(PortfolioReadDenied):
        adapter.get_holding(owner_id="alice", portfolio_id="missing", asset_id="stock:AAPL")
    with pytest.raises(PortfolioReadDenied):
        adapter.get_holding(owner_id="alice", portfolio_id="p1", asset_id="stock:MSFT")


def test_read_adapter_exposes_cost_basis_only_when_explicitly_requested():
    repo = InMemoryPortfolioAccountRepository()
    service = PortfolioService(repo)
    service.create_portfolio("p1", "Test", owner_id="alice", initial_cash=Decimal("100"))
    service.create_transaction(Transaction(
        "p1", "buy-1", "stock:AAPL", "BUY", Decimal("2"), Decimal("10"),
        Decimal("0"), "USD", NOW, NOW,
    ))
    holding = PortfolioReadAdapter(repo).get_holding(
        owner_id="alice", portfolio_id="p1", asset_id="stock:AAPL",
        include_cost_basis=True,
    )
    assert holding.average_cost == Decimal("10")
    assert holding.remaining_cost_basis == Decimal("20")

