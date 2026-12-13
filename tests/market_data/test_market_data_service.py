
from datetime import datetime, timezone, timedelta
from decimal import Decimal

import pytest

from backend.market_data.market_data_service import MarketDataService


class FakeBinanceProvider:
    def __init__(self, price=Decimal("48087.11")):
        self.price = price

    def get_latest_price(self, symbol):
        return {
            "symbol": symbol,
            "price": self.price,
            "currency": "USDT",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "source": "binance"
        }


class FakeExchangeRateProvider:
    def __init__(
        self,
        rate=Decimal("0.9998"),
        timestamp=None,
        base_currency="USDT",
        quote_currency="USD"
    ):
        self.rate = rate
        self.timestamp = timestamp or datetime.now(
            timezone.utc
        ).isoformat()
        self.base_currency = base_currency
        self.quote_currency = quote_currency

    def get_usdt_to_usd(self):
        return {
            "base_currency": self.base_currency,
            "quote_currency": self.quote_currency,
            "rate": self.rate,
            "timestamp": self.timestamp,
            "source": "coingecko"
        }


def create_service(binance=None, exchange_rate=None):
    return MarketDataService(
        binance_provider=binance or FakeBinanceProvider(),
        exchange_rate_provider=(
            exchange_rate or FakeExchangeRateProvider()
        )
    )


def test_crypto_price_conversion_success():
    service = create_service()

    result = service.get_crypto_price_usd(
        asset_id="crypto:BTC",
        symbol="BTCUSDT"
    )

    expected_price = Decimal("48087.11") * Decimal("0.9998")

    assert result["asset_id"] == "crypto:BTC"
    assert result["symbol"] == "BTCUSDT"
    assert result["asset_type"] == "crypto"
    assert result["price"] == expected_price
    assert result["currency"] == "USD"
    assert result["source"] == "binance+coingecko"


def test_reject_stale_exchange_rate():
    old_timestamp = (
        datetime.now(timezone.utc) - timedelta(minutes=10)
    ).isoformat()

    service = create_service(
        exchange_rate=FakeExchangeRateProvider(
            timestamp=old_timestamp
        )
    )

    with pytest.raises(ValueError, match="Exchange rate is stale"):
        service.get_crypto_price_usd("crypto:BTC", "BTCUSDT")


def test_reject_future_exchange_rate_timestamp():
    future_timestamp = (
        datetime.now(timezone.utc) + timedelta(minutes=10)
    ).isoformat()

    service = create_service(
        exchange_rate=FakeExchangeRateProvider(
            timestamp=future_timestamp
        )
    )

    with pytest.raises(
        ValueError,
        match="Exchange rate timestamp is in the future"
    ):
        service.get_crypto_price_usd("crypto:BTC", "BTCUSDT")


def test_reject_invalid_exchange_rate_pair():
    service = create_service(
        exchange_rate=FakeExchangeRateProvider(
            base_currency="BTC",
            quote_currency="USD"
        )
    )

    with pytest.raises(
        ValueError,
        match="Unsupported exchange rate currency pair"
    ):
        service.get_crypto_price_usd("crypto:BTC", "BTCUSDT")


def test_reject_invalid_crypto_price():
    service = create_service(
        binance=FakeBinanceProvider(price=Decimal("-10"))
    )

    with pytest.raises(ValueError, match="Invalid crypto price"):
        service.get_crypto_price_usd("crypto:BTC", "BTCUSDT")
