from datetime import datetime, timezone
from decimal import Decimal

import pytest

from backend.market_data.market_data_service import MarketDataService


class FakeKrakenProvider:
    def __init__(
        self,
        price=Decimal("48087.11"),
        currency="USD",
    ):
        self.price = price
        self.currency = currency

    def get_latest_price(self, symbol):
        now = datetime.now(timezone.utc).isoformat()

        return {
            "symbol": symbol,
            "price": self.price,
            "currency": self.currency,
            "timestamp": now,
            "fetched_at": now,
            "source": "kraken",
        }


def create_service(kraken=None):
    return MarketDataService(
        kraken_provider=kraken or FakeKrakenProvider()
    )


def test_crypto_price_success():
    service = create_service()

    result = service.get_crypto_price_usd(
        asset_id="crypto:BTC",
        symbol="BTCUSDT",
    )

    assert result["asset_id"] == "crypto:BTC"
    assert result["symbol"] == "BTCUSDT"
    assert result["asset_type"] == "crypto"
    assert result["price"] == Decimal("48087.11")
    assert result["currency"] == "USD"
    assert result["source"] == "kraken"
    assert result["timestamp"].endswith("+00:00")


@pytest.mark.parametrize(
    "price",
    [
        Decimal("-10"),
        Decimal("0"),
        Decimal("NaN"),
        Decimal("Infinity"),
    ],
)
def test_reject_invalid_crypto_price(price):
    service = create_service(
        FakeKrakenProvider(price=price)
    )

    with pytest.raises(ValueError, match="Market price must be positive and finite"):
        service.get_crypto_price_usd("crypto:BTC", "BTCUSDT")


def test_reject_non_usd_currency():
    service = create_service(
        FakeKrakenProvider(currency="USDT")
    )

    with pytest.raises(
        ValueError,
        match="Kraken must return USD prices",
    ):
        service.get_crypto_price_usd("crypto:BTC", "BTCUSDT")


def test_can_trigger_alert():
    timestamp = datetime.now(timezone.utc).isoformat()

    service = create_service()

    result = service.can_trigger_alert(
        asset_type="crypto",
        market_timestamp=timestamp,
    )

    assert isinstance(result, bool)
