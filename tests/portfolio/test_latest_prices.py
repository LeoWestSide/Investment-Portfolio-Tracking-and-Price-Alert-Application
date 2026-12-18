from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from backend.portfolio.exceptions import MarketPriceError
from backend.portfolio.latest_prices import DynamoDBLatestPriceProvider


NOW = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)


class Table:
    def __init__(self, item):
        self.item = item
        self.requests = []

    def get_item(self, **kwargs):
        self.requests.append(kwargs)
        return {"Item": self.item} if self.item else {}


def item(**updates):
    return {
        "asset_id": "stock:AAPL", "symbol": "AAPL", "asset_type": "stock",
        "price": Decimal("120.00"), "currency": "USD",
        "timestamp": "2026-12-18T11:59:00Z",
        "fetched_at": "2026-12-18T11:59:10Z", "source": "fixture",
        **updates,
    }


def provider(table):
    return DynamoDBLatestPriceProvider(
        table,
        max_age_by_asset_type={
            "stock": timedelta(minutes=5), "crypto": timedelta(seconds=60),
        },
        clock=lambda: NOW,
    )


def test_latest_prices_reads_exact_key_consistently_and_validates_full_contract():
    table = Table(item())
    quote = provider(table).get_record("stock:AAPL")
    assert quote.price == Decimal("120.00")
    assert quote.currency == "USD"
    assert table.requests == [{"Key": {"asset_id": "stock:AAPL"}, "ConsistentRead": True}]


def test_latest_prices_accepts_tv2_normalized_crypto_provider_symbol_alias():
    crypto_item = item(
        asset_id="crypto:BTC", symbol="BTCUSDT", asset_type="crypto",
    )
    table = Table(crypto_item)
    assert provider(table).get_record("crypto:BTC").symbol == "BTCUSDT"
    assert table.requests[0]["Key"] == {"asset_id": "crypto:BTC"}


@pytest.mark.parametrize("updates", [
    {"asset_id": "stock:MSFT"},
    {"symbol": "aapl"},
    {"price": 120.0},
    {"price": Decimal("NaN")},
    {"currency": "usD"},
    {"currency": "EUR"},
    {"symbol": "BTCUSDC", "asset_id": "stock:AAPL"},
    {"fetched_at": "2026-12-18T11:00:00Z"},
    {"timestamp": "2026-12-18T12:01:00Z"},
    {"timestamp": "2026-12-18T11:00:00+00:00"},
])
def test_latest_prices_rejects_invalid_identity_values_and_times(updates):
    with pytest.raises(MarketPriceError):
        provider(Table(item(**updates))).get_record("stock:AAPL")


def test_latest_prices_missing_quote_is_not_zero_and_invalid_asset_is_rejected():
    with pytest.raises(KeyError):
        provider(Table(None)).get_latest_price("stock:AAPL")
    with pytest.raises(MarketPriceError):
        provider(Table(item())).get_record("AAPL")
