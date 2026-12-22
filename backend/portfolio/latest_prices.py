"""Read-only DynamoDB adapter for the shared LatestPrices contract."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import re

from botocore.exceptions import BotoCoreError, ClientError

from .exceptions import MarketDataUnavailableError, MarketPriceError


_ASSET_ID = re.compile(r"^(stock|crypto):([A-Z0-9][A-Z0-9._-]*)$")
_CRYPTO_QUOTE_SUFFIXES = ("USDT", "USDC", "FDUSD", "BTC", "ETH", "BNB")


@dataclass(frozen=True)
class LatestPrice:
    asset_id: str
    symbol: str
    asset_type: str
    price: Decimal
    currency: str
    timestamp: datetime
    fetched_at: datetime
    source: str


class DynamoDBLatestPriceProvider:
    """Fetch one exact asset partition; never scans or writes the TV2 table."""

    def __init__(
        self,
        table: object,
        *,
        max_age_by_asset_type: dict[str, timedelta],
        clock=None,
    ) -> None:
        self._table = table
        self._max_age = dict(max_age_by_asset_type)
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        if set(self._max_age) != {"stock", "crypto"} or any(
            not isinstance(age, timedelta) or age <= timedelta(0)
            for age in self._max_age.values()
        ):
            raise ValueError("positive stock and crypto freshness limits are required")

    def max_age_for_asset(self, asset_id: str) -> timedelta:
        match = _ASSET_ID.fullmatch(asset_id) if isinstance(asset_id, str) else None
        if match is None:
            raise MarketPriceError("asset_id is not canonical")
        return self._max_age[match.group(1)]

    def get_record(self, asset_id: str) -> LatestPrice:
        match = _ASSET_ID.fullmatch(asset_id) if isinstance(asset_id, str) else None
        if match is None:
            raise MarketPriceError("asset_id is not canonical")
        asset_type, symbol = match.groups()
        try:
            response = self._table.get_item(
                Key={"asset_id": asset_id}, ConsistentRead=True
            )
        except ClientError as error:
            code = error.response.get("Error", {}).get("Code", "")
            if code in {"AccessDenied", "AccessDeniedException", "UnauthorizedOperation"}:
                raise MarketDataUnavailableError(
                    "LatestPrices read access is not authorized",
                    reason="access_denied",
                ) from error
            if code == "ResourceNotFoundException":
                raise MarketDataUnavailableError(
                    "LatestPrices table is unavailable",
                    reason="table_not_found",
                ) from error
            raise MarketDataUnavailableError(
                "LatestPrices read is unavailable",
                reason="service_unavailable",
            ) from error
        except BotoCoreError as error:
            raise MarketDataUnavailableError(
                "LatestPrices read is unavailable",
                reason="service_unavailable",
            ) from error
        row = response.get("Item")
        if not isinstance(row, dict):
            raise KeyError(asset_id)
        required = {
            "asset_id", "symbol", "asset_type", "price", "currency",
            "timestamp", "fetched_at", "source",
        }
        if not required.issubset(row):
            raise MarketPriceError("LatestPrices record is incomplete")
        provider_symbol = row["symbol"]
        symbol_matches = provider_symbol == symbol
        if asset_type == "crypto" and isinstance(provider_symbol, str):
            symbol_matches = symbol_matches or any(
                provider_symbol == symbol + suffix
                for suffix in _CRYPTO_QUOTE_SUFFIXES
            )
        if (
            row["asset_id"] != asset_id
            or not symbol_matches
            or row["asset_type"] != asset_type
        ):
            raise MarketPriceError("LatestPrices asset identity does not match key")
        currency = row["currency"]
        if currency != "USD":
            raise MarketPriceError("LatestPrices currency must be USD for this MVP")
        for field in ("source",):
            if not isinstance(row[field], str) or not row[field].strip():
                raise MarketPriceError(f"LatestPrices {field} is invalid")
        price = row["price"]
        if isinstance(price, float) or not isinstance(price, Decimal):
            raise MarketPriceError("LatestPrices price must be DynamoDB Decimal")
        if not price.is_finite() or price <= 0:
            raise MarketPriceError("LatestPrices price must be finite and positive")
        timestamp = _parse_utc(row["timestamp"], "timestamp")
        fetched_at = _parse_utc(row["fetched_at"], "fetched_at")
        now = self._clock()
        if now.utcoffset() is None or now.utcoffset().total_seconds() != 0:
            raise MarketPriceError("provider clock must use UTC")
        if timestamp > now or fetched_at > now:
            raise MarketPriceError("LatestPrices timestamp is in the future")
        max_age = self._max_age[asset_type]
        if now - fetched_at > max_age:
            raise MarketPriceError("LatestPrices record is stale")
        return LatestPrice(
            asset_id=asset_id,
            symbol=provider_symbol,
            asset_type=asset_type,
            price=price,
            currency=currency,
            timestamp=timestamp,
            fetched_at=fetched_at,
            source=row["source"].strip(),
        )

    def get_latest_price(self, asset_id: str) -> tuple[Decimal, str, datetime]:
        quote = self.get_record(asset_id)
        return quote.price, quote.currency, quote.timestamp

    def get_historical_prices(self, asset_id, start, end, interval):
        raise NotImplementedError("Historical prices require the TV2 history adapter")


def _parse_utc(value: object, field: str) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise MarketPriceError(f"LatestPrices {field} must be UTC ISO-8601")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as error:
        raise MarketPriceError(f"LatestPrices {field} is malformed") from error
    if parsed.utcoffset() is None or parsed.utcoffset().total_seconds() != 0:
        raise MarketPriceError(f"LatestPrices {field} must use UTC")
    return parsed
