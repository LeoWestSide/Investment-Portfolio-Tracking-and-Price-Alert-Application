from decimal import Decimal

import pytest

from backend.market_data.normalizer import MarketDataNormalizer


@pytest.fixture
def provider_data():
    return {
        "price": Decimal("95000.50"),
        "currency": "USD",
        "timestamp": "2026-12-13T04:00:00+00:00",
        "fetched_at": "2026-12-13T04:00:05+00:00",
        "source": "binance"
    }


def test_normalize_crypto_success(provider_data):
    result = MarketDataNormalizer.normalize(
        asset_id="crypto:BTC",
        symbol="btcusdt",
        asset_type="crypto",
        provider_data=provider_data
    )

    assert result["asset_id"] == "crypto:BTC"
    assert result["symbol"] == "BTCUSDT"
    assert result["asset_type"] == "crypto"
    assert result["price"] == Decimal("95000.50")
    assert result["currency"] == "USD"
    assert result["source"] == "binance"


def test_normalize_stock_success(provider_data):
    provider_data["source"] = "twelvedata"

    result = MarketDataNormalizer.normalize(
        asset_id="stock:AAPL",
        symbol="aapl",
        asset_type="stock",
        provider_data=provider_data
    )

    assert result["asset_id"] == "stock:AAPL"
    assert result["symbol"] == "AAPL"
    assert result["asset_type"] == "stock"
    assert result["source"] == "twelvedata"


def test_normalize_invalid_asset_type(provider_data):
    with pytest.raises(ValueError):
        MarketDataNormalizer.normalize(
            "gold:XAU",
            "XAU",
            "commodity",
            provider_data
        )


def test_normalize_negative_price(provider_data):
    provider_data["price"] = Decimal("-10")

    with pytest.raises(ValueError):
        MarketDataNormalizer.normalize(
            "crypto:BTC",
            "BTCUSDT",
            "crypto",
            provider_data
        )


def test_normalize_missing_timestamp(provider_data):
    provider_data["timestamp"] = None

    with pytest.raises(ValueError):
        MarketDataNormalizer.normalize(
            "crypto:BTC",
            "BTCUSDT",
            "crypto",
            provider_data
        )


def test_normalize_timestamp_without_timezone(provider_data):
    provider_data["timestamp"] = "2026-12-13T04:00:00"

    with pytest.raises(ValueError):
        MarketDataNormalizer.normalize(
            "crypto:BTC",
            "BTCUSDT",
            "crypto",
            provider_data
        )


def test_normalize_missing_source(provider_data):
    provider_data["source"] = None

    with pytest.raises(ValueError):
        MarketDataNormalizer.normalize(
            "crypto:BTC",
            "BTCUSDT",
            "crypto",
            provider_data
        )