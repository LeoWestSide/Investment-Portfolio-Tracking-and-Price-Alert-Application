
from decimal import Decimal
from unittest.mock import Mock

import pytest
import requests

from backend.market_data.binance_provider import BinanceProvider


@pytest.fixture
def provider():
    return BinanceProvider()


def test_get_latest_price_success(provider, mocker):
    mock_response = Mock()
    mock_response.json.return_value = [
        {
            "id": 12345,
            "price": "48087.11000000",
            "qty": "0.001",
            "time": 1797163200000,
            "isBuyerMaker": False,
            "isBestMatch": True
        }
    ]

    mocker.patch.object(
        provider.session,
        "get",
        return_value=mock_response
    )

    result = provider.get_latest_price("BTCUSDT")

    assert result["symbol"] == "BTCUSDT"
    assert result["price"] == Decimal("48087.11000000")
    assert result["currency"] == "USDT"
    assert result["source"] == "binance"
    assert result["timestamp"] is not None
    assert result["fetched_at"] is not None

def test_get_latest_price_empty_symbol(provider):
    with pytest.raises(ValueError):
        provider.get_latest_price("")


def test_get_latest_price_http_error(provider, mocker):
    mock_response = Mock()
    mock_response.raise_for_status.side_effect = (
        requests.HTTPError("HTTP 500")
    )

    mocker.patch.object(
        provider.session,
        "get",
        return_value=mock_response
    )

    with pytest.raises(RuntimeError):
        provider.get_latest_price("BTCUSDT")


def test_get_historical_prices_success(provider, mocker):
    mock_response = Mock()
    mock_response.json.return_value = [
        [
            1797033600000,
            "48000.00",
            "49000.00",
            "47000.00",
            "48500.00",
            "100.50"
        ]
    ]

    mocker.patch.object(
        provider.session,
        "get",
        return_value=mock_response
    )

    result = provider.get_historical_prices(
        "BTCUSDT",
        interval="1d",
        limit=1
    )

    assert len(result) == 1
    assert result[0]["open"] == Decimal("48000.00")
    assert result[0]["high"] == Decimal("49000.00")
    assert result[0]["low"] == Decimal("47000.00")
    assert result[0]["close"] == Decimal("48500.00")
    assert result[0]["volume"] == Decimal("100.50")


def test_get_historical_prices_invalid_interval(provider):
    with pytest.raises(ValueError):
        provider.get_historical_prices(
            "BTCUSDT",
            interval="invalid"
        )


def test_get_historical_prices_invalid_limit(provider):
    with pytest.raises(ValueError):
        provider.get_historical_prices(
            "BTCUSDT",
            limit=2000
        )
