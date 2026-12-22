"""Read-only, owner-scoped portfolio view for trusted integrations.

This adapter is intended to sit behind a service-to-service authorizer or be
used in-process. Do not expose the repository directly to TV2.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from .models import Holding


class PortfolioReadDenied(PermissionError):
    """Raised when portfolio identity, ownership, or holding cannot be proven."""


@dataclass(frozen=True)
class PortfolioHoldingView:
    portfolio_id: str
    asset_id: str
    currency: str
    quantity: Decimal
    average_cost: Decimal | None = None
    remaining_cost_basis: Decimal | None = None


@dataclass(frozen=True)
class PortfolioView:
    portfolio_id: str
    currency: str
    open_asset_ids: tuple[str, ...]


class PortfolioReadAdapter:
    """Return the minimum portfolio data required by a portfolio alert."""

    def __init__(self, repository: object) -> None:
        self._repository = repository

    def get_portfolio(
        self,
        *,
        owner_id: str,
        portfolio_id: str,
    ) -> PortfolioView:
        account = self._owned_account(owner_id, portfolio_id)
        return PortfolioView(
            portfolio_id=account.portfolio_id,
            currency=account.currency,
            open_asset_ids=tuple(sorted(
                asset_id for asset_id, holding in account.holdings.items()
                if holding.quantity > 0
            )),
        )

    def get_holding(
        self,
        *,
        owner_id: str,
        portfolio_id: str,
        asset_id: str,
        include_cost_basis: bool = False,
    ) -> PortfolioHoldingView:
        account = self._owned_account(owner_id, portfolio_id)
        holding: Holding | None = account.holdings.get(asset_id)
        if holding is None or holding.quantity <= 0:
            # Use the same denial for absent portfolios, wrong owners, and
            # absent holdings so callers cannot use the adapter to enumerate IDs.
            raise PortfolioReadDenied("portfolio access denied")
        return PortfolioHoldingView(
            portfolio_id=account.portfolio_id,
            asset_id=holding.asset_id,
            currency=holding.currency,
            quantity=holding.quantity,
            average_cost=holding.average_cost if include_cost_basis else None,
            remaining_cost_basis=(
                holding.remaining_cost_basis if include_cost_basis else None
            ),
        )

    def _owned_account(self, owner_id: str, portfolio_id: str):
        if not isinstance(owner_id, str) or not owner_id.strip():
            raise PortfolioReadDenied("portfolio access denied")
        if not isinstance(portfolio_id, str) or not portfolio_id.strip():
            raise PortfolioReadDenied("portfolio access denied")
        getter = getattr(self._repository, "get_portfolio", None)
        if not callable(getter):
            raise PortfolioReadDenied("portfolio access denied")
        try:
            account = getter(portfolio_id)
        except (KeyError, LookupError) as error:
            raise PortfolioReadDenied("portfolio access denied") from error
        if not account.owner_id or account.owner_id != owner_id:
            raise PortfolioReadDenied("portfolio access denied")
        return account
