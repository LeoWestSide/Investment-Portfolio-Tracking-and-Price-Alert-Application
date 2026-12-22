from datetime import datetime, timedelta
from decimal import Decimal
from time import sleep

from .accounts import PortfolioAccountRepository
from .exceptions import ConcurrentPortfolioUpdate, MarketPriceError, ValidationError
from .holdings import calculate_holdings
from .market_data import MarketDataProvider
from .models import Holding, PortfolioAccount, PortfolioSnapshot, Transaction
from .pnl import realized_pnl_by_transaction
from .repository import TransactionRepository
from .snapshots import (
    InMemorySnapshotRepository,
    SnapshotRepository,
    create_portfolio_snapshot,
    snapshot_performance,
)
from .transactions import decimal_from, validate_transaction
from .valuation import value_portfolio


class PortfolioService:
    def __init__(
        self,
        repository: TransactionRepository,
        snapshot_repository: SnapshotRepository | None = None,
    ) -> None:
        self.repository = repository
        self.snapshot_repository = snapshot_repository or InMemorySnapshotRepository()

    def create_portfolio(
        self,
        portfolio_id: str,
        name: str,
        *,
        currency: str = "USD",
        initial_cash: Decimal = Decimal("0"),
        owner_id: str | None = None,
    ) -> PortfolioAccount:
        repository = self._account_repository()
        return repository.create_portfolio(
            portfolio_id,
            name,
            currency,
            initial_cash,
            owner_id=owner_id,
        )

    def get_portfolio(self, portfolio_id: str) -> PortfolioAccount:
        return self._account_repository().get_portfolio(portfolio_id)

    def list_portfolios(self, owner_id: str | None = None) -> list[PortfolioAccount]:
        return self._account_repository().list_portfolios(owner_id=owner_id)

    def rename_portfolio(self, portfolio_id: str, name: str) -> PortfolioAccount:
        return self._account_repository().rename_portfolio(portfolio_id, name)

    def delete_portfolio(self, portfolio_id: str) -> None:
        self._account_repository().delete_portfolio(portfolio_id)

    def create_snapshot(
        self,
        portfolio_id: str,
        latest_prices: dict[str, object],
        *,
        timestamp: datetime,
        currencies: dict[str, str] | None = None,
        portfolio_currency: str = "USD",
    ) -> PortfolioSnapshot:
        snapshot = create_portfolio_snapshot(
            portfolio_id,
            self.get_holdings(portfolio_id),
            latest_prices,
            timestamp=timestamp,
            currencies=currencies,
            portfolio_currency=portfolio_currency,
        )
        return self.snapshot_repository.add(snapshot)

    def get_snapshots(self, portfolio_id: str) -> list[PortfolioSnapshot]:
        return self.snapshot_repository.list(portfolio_id)

    def get_snapshot_performance(
        self,
        portfolio_id: str,
        *,
        periods_per_year: int = 252,
        risk_free_rate: float = 0.0,
    ) -> dict[str, object]:
        return snapshot_performance(
            self.get_snapshots(portfolio_id),
            periods_per_year=periods_per_year,
            risk_free_rate=risk_free_rate,
        )

    def create_transaction(self, transaction: Transaction) -> Transaction:
        validate_transaction(transaction)
        atomic_apply = getattr(self.repository, "apply_transaction", None)
        if callable(atomic_apply):
            for attempt in range(3):
                try:
                    return atomic_apply(transaction)
                except ConcurrentPortfolioUpdate:
                    if attempt == 2:
                        raise
                    sleep(0.01 * (2 ** attempt))
        existing = self.repository.list(
            portfolio_id=transaction.portfolio_id,
            asset_id=transaction.asset_id,
        )
        calculate_holdings(existing + [transaction])
        return self.repository.add(transaction)

    def _account_repository(self) -> PortfolioAccountRepository:
        required = (
            "create_portfolio",
            "get_portfolio",
            "list_portfolios",
            "rename_portfolio",
            "delete_portfolio",
        )
        if not all(callable(getattr(self.repository, method, None)) for method in required):
            raise ValidationError("configured repository does not support portfolio CRUD")
        return self.repository  # type: ignore[return-value]

    def get_transactions(
        self,
        portfolio_id: str,
        asset_id: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> list[Transaction]:
        transactions = self.repository.list(portfolio_id, asset_id)
        if start is not None:
            transactions = [
                item for item in transactions
                if item.executed_at >= start
            ]
        if end is not None:
            transactions = [
                item for item in transactions
                if item.executed_at <= end
            ]
        return transactions

    def get_holdings(self, portfolio_id: str) -> dict[str, Holding]:
        account_getter = getattr(self.repository, "get_portfolio", None)
        if callable(account_getter):
            return account_getter(portfolio_id).holdings
        return calculate_holdings(
            self.repository.list(portfolio_id=portfolio_id)
        )

    def get_realized_pnl(self, portfolio_id: str) -> dict[str, object]:
        transactions = self.repository.list(portfolio_id=portfolio_id)
        by_transaction = realized_pnl_by_transaction(transactions)
        by_asset: dict[str, object] = {}
        for transaction in transactions:
            if transaction.transaction_type == "SELL":
                by_asset[transaction.asset_id] = (
                    by_asset.get(transaction.asset_id, 0)
                    + by_transaction[transaction.transaction_id]
                )
        total = sum(by_transaction.values(), 0)
        return {
            "by_transaction": by_transaction,
            "by_asset": by_asset,
            "total": total,
        }

    def get_valuation(
        self,
        portfolio_id: str,
        latest_prices: dict[str, object],
        currencies: dict[str, str] | None = None,
        portfolio_currency: str = "USD",
    ) -> dict[str, object]:
        holdings = self.get_holdings(portfolio_id)
        valuation = value_portfolio(
            holdings,
            latest_prices,
            currencies,
            portfolio_currency,
        )
        realized = self.get_realized_pnl(portfolio_id)["total"]
        valuation["realized_pnl"] = realized
        valuation["total_pnl"] = realized + valuation["unrealized_pnl"]
        return valuation

    def get_valuation_from_provider(
        self,
        portfolio_id: str,
        provider: MarketDataProvider,
        *,
        as_of: datetime,
        max_age_by_asset: dict[str, timedelta],
        portfolio_currency: str = "USD",
    ) -> dict[str, object]:
        if not isinstance(as_of, datetime) or as_of.utcoffset() is None:
            raise ValidationError("as_of must be a timezone-aware datetime")
        if as_of.utcoffset().total_seconds() != 0:
            raise ValidationError("as_of must use UTC")

        holdings = self.get_holdings(portfolio_id)
        prices: dict[str, object] = {}
        currencies: dict[str, str] = {}
        price_timestamps: dict[str, datetime] = {}
        get_record = getattr(provider, "get_record", None)
        for asset_id in holdings:
            if asset_id not in max_age_by_asset:
                raise ValidationError(f"Missing freshness policy for {asset_id}")
            max_age = max_age_by_asset[asset_id]
            if not isinstance(max_age, timedelta) or max_age <= timedelta(0):
                raise ValidationError(
                    f"Freshness policy for {asset_id} must be a positive timedelta"
                )
            try:
                if callable(get_record):
                    quote = get_record(asset_id)
                    price = quote.price
                    currency = quote.currency
                    timestamp = quote.fetched_at
                else:
                    price, currency, timestamp = provider.get_latest_price(asset_id)
            except KeyError as error:
                raise MarketPriceError(
                    f"Missing latest price for {asset_id}"
                ) from error
            if not isinstance(timestamp, datetime) or timestamp.utcoffset() is None:
                raise MarketPriceError(
                    f"Latest price timestamp for {asset_id} must be timezone-aware"
                )
            if timestamp.utcoffset().total_seconds() != 0:
                raise MarketPriceError(
                    f"Latest price timestamp for {asset_id} must use UTC"
                )
            if timestamp > as_of:
                raise MarketPriceError(
                    f"Latest price timestamp for {asset_id} is in the future"
                )
            if as_of - timestamp > max_age:
                raise MarketPriceError(f"Latest price for {asset_id} is stale")
            decimal_from(price, f"latest_price for {asset_id}")
            prices[asset_id] = price
            currencies[asset_id] = currency
            price_timestamps[asset_id] = timestamp

        valuation = self.get_valuation(
            portfolio_id,
            prices,
            currencies,
            portfolio_currency,
        )
        valuation["asset_price_fetched_at"] = price_timestamps
        return valuation
