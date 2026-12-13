
from decimal import Decimal
from unittest.mock import Mock, patch

import pytest
import requests

from backend.market_data.exchange_rate_provider import (
    ExchangeRateProvider
)


@patch("backend.market_data.exchange_rate_provider.requests.Session.get")
def test_get_usdt_to_usd_success(mock_get):
    mock_response = Mock()

    mock_response.json.return_value = {
        "tether": {
            "usd": 0.9998,
            "last_updated_at": 1797163200
        }
    }

    mock_get.return_value = mock_response

    provider = ExchangeRateProvider()
    result = provider.get_usdt_to_usd()

    assert result["base_currency"] == "USDT"
    assert result["quote_currency"] == "USD"
    assert result["rate"] == Decimal("0.9998")
    assert result["source"] == "coingecko"
    assert result["timestamp"] is not None


@patch("backend.market_data.exchange_rate_provider.requests.Session.get")
def test_api_request_failure(mock_get):
    mock_get.side_effect = requests.RequestException()

    provider = ExchangeRateProvider()

    with pytest.raises(RuntimeError, match="CoinGecko API request failed"):
        provider.get_usdt_to_usd()


@patch("backend.market_data.exchange_rate_provider.requests.Session.get")
def test_invalid_exchange_rate(mock_get):
    mock_response = Mock()

    mock_response.json.return_value = {
        "tether": {
            "usd": -1,
            "last_updated_at": 1797163200
        }
    }

    mock_get.return_value = mock_response

    provider = ExchangeRateProvider()

    with pytest.raises(ValueError, match="Invalid USDT/USD exchange rate data"):
        provider.get_usdt_to_usd()


@patch("backend.market_data.exchange_rate_provider.requests.Session.get")
def test_missing_exchange_rate(mock_get):
    mock_response = Mock()
    mock_response.json.return_value = {}

    mock_get.return_value = mock_response

    provider = ExchangeRateProvider()

    with pytest.raises(ValueError, match="Invalid USDT/USD exchange rate data"):
        provider.get_usdt_to_usd()
