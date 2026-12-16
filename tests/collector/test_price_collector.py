
from unittest.mock import Mock

import pytest

from backend.collector.price_collector import PriceCollector


@pytest.fixture
def dependencies():
    market_data = Mock()
    stock_provider = Mock()
    latest_repo = Mock()
    history_repo = Mock()

    latest_repo.save_price.return_value = True
    history_repo.save_history.return_value = "test/history.json"

    collector = PriceCollector(
        market_data_service=market_data,
        stock_provider=stock_provider,
        latest_prices_repo=latest_repo,
        price_history_repo=history_repo,
    )

    return {
        "collector": collector,
        "market_data": market_data,
        "stock_provider": stock_provider,
        "latest_repo": latest_repo,
        "history_repo": history_repo,
    }


def test_init_requires_repositories():
    with pytest.raises(ValueError):
        PriceCollector(
            latest_prices_repo=None,
            price_history_repo=Mock(),
        )

    with pytest.raises(ValueError):
        PriceCollector(
            latest_prices_repo=Mock(),
            price_history_repo=None,
        )


def test_collect_stock_success(dependencies, monkeypatch):
    collector = dependencies["collector"]
    stock_provider = dependencies["stock_provider"]
    latest_repo = dependencies["latest_repo"]
    history_repo = dependencies["history_repo"]

    normalized = {
        "asset_id": "stock:AAPL",
        "symbol": "AAPL",
        "asset_type": "stock",
        "price": 250,
        "currency": "USD",
        "timestamp": "2026-12-16T10:00:00+00:00",
        "fetched_at": "2026-12-16T10:01:00+00:00",
        "source": "twelvedata",
    }

    monkeypatch.setattr(
        "backend.collector.price_collector.MarketDataNormalizer.normalize",
        Mock(return_value=normalized),
    )

    stock_provider.get_latest_price.return_value = {
        "price": 250,
        "currency": "USD",
        "timestamp": "2026-12-16T10:00:00+00:00",
        "fetched_at": "2026-12-16T10:01:00+00:00",
        "source": "twelvedata",
    }

    candles = [
        {
            "timestamp": "2026-12-15T00:00:00+00:00",
            "open": 245,
            "high": 252,
            "low": 244,
            "close": 250,
            "volume": 1000,
        }
    ]

    stock_provider.get_historical_prices.return_value = candles

    result = collector.collect_asset(
        "stock:AAPL",
        collector.ASSETS["stock:AAPL"],
    )

    assert result["status"] == "SUCCESS"
    assert result["latest_price_saved"] is True
    assert result["history_saved"] is True

    latest_repo.save_price.assert_called_once_with(normalized)
    history_repo.save_history.assert_called_once()

    saved_candles = history_repo.save_history.call_args.args[1]
    assert saved_candles[0]["currency"] == "USD"


def test_collect_crypto_success(dependencies):
    collector = dependencies["collector"]
    market_data = dependencies["market_data"]
    latest_repo = dependencies["latest_repo"]
    history_repo = dependencies["history_repo"]

    normalized = {
        "asset_id": "crypto:BTC",
        "symbol": "BTCUSDT",
        "asset_type": "crypto",
        "price": 90000,
        "currency": "USD",
        "timestamp": "2026-12-16T10:00:00+00:00",
        "fetched_at": "2026-12-16T10:01:00+00:00",
        "source": "binance+coingecko",
    }

    market_data.get_crypto_price_usd.return_value = normalized
    market_data.kraken.get_historical_prices.return_value = [
        {
            "timestamp": "2026-12-15T00:00:00+00:00",
            "open": 89000,
            "high": 91000,
            "low": 88000,
            "close": 90000,
            "volume": 10,
        }
    ]

    result = collector.collect_asset(
        "crypto:BTC",
        collector.ASSETS["crypto:BTC"],
    )

    assert result["status"] == "SUCCESS"
    assert result["latest_price_saved"] is True

    market_data.get_crypto_price_usd.assert_called_once_with(
        "crypto:BTC",
        "BTCUSDT",
    )

    saved_candles = history_repo.save_history.call_args.args[1]
    assert saved_candles[0]["currency"] == "USD"


def test_older_price_is_skipped_but_history_is_saved(dependencies):
    collector = dependencies["collector"]
    dependencies["latest_repo"].save_price.return_value = False

    dependencies["market_data"].get_crypto_price_usd.return_value = {
        "asset_id": "crypto:BTC",
        "symbol": "BTCUSDT",
        "asset_type": "crypto",
        "price": 90000,
        "currency": "USD",
        "timestamp": "2026-12-16T10:00:00+00:00",
        "fetched_at": "2026-12-16T10:01:00+00:00",
        "source": "binance+coingecko",
    }

    dependencies["market_data"].kraken.get_historical_prices.return_value = [
        {
            "timestamp": "2026-12-15T00:00:00+00:00",
            "open": 89000,
            "high": 91000,
            "low": 88000,
            "close": 90000,
            "volume": 10,
        }
    ]

    result = collector.collect_asset(
        "crypto:BTC",
        collector.ASSETS["crypto:BTC"],
    )

    assert result["status"] == "SUCCESS"
    assert result["latest_price_saved"] is False
    assert result["latest_price_status"] == "SKIPPED_OLDER_TIMESTAMP"
    dependencies["history_repo"].save_history.assert_called_once()


def test_invalid_stock_currency_fails(dependencies):
    collector = dependencies["collector"]
    dependencies["stock_provider"].get_latest_price.return_value = {
        "price": 250,
        "currency": "EUR",
        "timestamp": "2026-12-16T10:00:00+00:00",
        "fetched_at": "2026-12-16T10:01:00+00:00",
        "source": "twelvedata",
    }

    result = collector.collect_asset(
        "stock:AAPL",
        collector.ASSETS["stock:AAPL"],
    )

    assert result["status"] == "FAILED"
    dependencies["latest_repo"].save_price.assert_not_called()
    dependencies["history_repo"].save_history.assert_not_called()


def test_collect_all_continues_after_asset_failure(dependencies):
    collector = dependencies["collector"]

    collector.collect_asset = Mock(
        side_effect=[
            {"asset_id": "stock:AAPL", "status": "SUCCESS"},
            {"asset_id": "stock:TSLA", "status": "FAILED"},
            {"asset_id": "crypto:BTC", "status": "SUCCESS"},
            {"asset_id": "crypto:ETH", "status": "SUCCESS"},
        ]
    )

    result = collector.collect_all()

    assert result["total"] == 4
    assert result["successful"] == 3
    assert result["failed"] == 1
    assert len(result["results"]) == 4
    assert collector.collect_asset.call_count == 4


