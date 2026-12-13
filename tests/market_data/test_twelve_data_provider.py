from decimal import Decimal
from unittest.mock import Mock

import pytest
import requests

from backend.market_data.twelve_data_provider import TwelveDataProvider


@pytest.fixture
def provider(mocker):
    mocker.patch.dict(
        "os.environ",
        {"TWELVE_DATA_API_KEY": "test_api_key"}
    )

    return TwelveDataProvider()

def test_get_latest_price_success(provider, mocker):
    mock_response = Mock()
    mock_response.json.return_value = {
        "symbol": "AAPL",
        "close": "278.28000",
        "currency": "USD",
        "timestamp": 1797163200
    }

    mocker.patch.object(
        provider.session,
        "get",
        return_value=mock_response
    )

    result = provider.get_latest_price("AAPL")

    assert result["symbol"] == "AAPL"
    assert result["price"] == Decimal("278.28000")
    assert result["currency"] == "USD"
    assert result["source"] == "twelvedata"
    assert result["timestamp"] is not None


def test_get_latest_price_empty_symbol(provider):
    with pytest.raises(ValueError):
        provider.get_latest_price("")


def test_get_latest_price_api_error(provider, mocker):
    mock_response = Mock()
    mock_response.json.return_value = {
        "status": "error",
        "message": "Invalid API call"
    }

    mocker.patch.object(
        provider.session,
        "get",
        return_value=mock_response
    )

    with pytest.raises((RuntimeError, ValueError)):
        provider.get_latest_price("INVALID")


def test_get_historical_prices_success(provider, mocker):
    mock_response = Mock()
    mock_response.json.return_value = {
        "meta": {
            "symbol": "AAPL",
            "exchange_timezone": "America/New_York"
        },
        "values": [
            {
                "datetime": "2026-12-10",
                "open": "275.00",
                "high": "280.00",
                "low": "273.00",
                "close": "278.00",
                "volume": "1000000"
            }
        ]
    }

    mocker.patch.object(
        provider.session,
        "get",
        return_value=mock_response
    )

    result = provider.get_historical_prices(
        "AAPL",
        interval="1day",
        outputsize=30
    )

    assert len(result) == 1
    assert result[0]["open"] == Decimal("275.00")
    assert result[0]["high"] == Decimal("280.00")
    assert result[0]["low"] == Decimal("273.00")
    assert result[0]["close"] == Decimal("278.00")
    assert result[0]["volume"] == Decimal("1000000")


def test_get_historical_prices_api_error(provider, mocker):
    mock_response = Mock()
    mock_response.json.return_value = {
        "status": "error",
        "message": "Invalid interval"
    }

    mocker.patch.object(
        provider.session,
        "get",
        return_value=mock_response
    )

    with pytest.raises((RuntimeError, ValueError)):
        provider.get_historical_prices(
            "AAPL",
            interval="invalid",
            outputsize=30
        )