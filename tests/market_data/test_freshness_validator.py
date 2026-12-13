
from datetime import datetime, timezone, timedelta

import pytest

from backend.market_data.freshness_validator import MarketDataFreshness


NOW = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)


def test_crypto_price_is_fresh():
    timestamp = (NOW - timedelta(minutes=2)).isoformat()

    result = MarketDataFreshness.evaluate(
        asset_type="crypto",
        timestamp=timestamp,
        now=NOW
    )

    assert result["is_fresh"] is True
    assert result["can_trigger_alert"] is True
    assert result["reason"] == "fresh"


def test_crypto_price_is_stale():
    timestamp = (NOW - timedelta(minutes=10)).isoformat()

    result = MarketDataFreshness.evaluate(
        asset_type="crypto",
        timestamp=timestamp,
        now=NOW
    )

    assert result["is_fresh"] is False
    assert result["can_trigger_alert"] is False
    assert result["reason"] == "stale"


def test_stock_price_is_fresh_during_market_hours():
    timestamp = (NOW - timedelta(minutes=10)).isoformat()

    result = MarketDataFreshness.evaluate(
        asset_type="stock",
        timestamp=timestamp,
        market_is_open=True,
        now=NOW
    )

    assert result["is_fresh"] is True
    assert result["can_trigger_alert"] is True


def test_stock_price_is_stale_during_market_hours():
    timestamp = (NOW - timedelta(minutes=20)).isoformat()

    result = MarketDataFreshness.evaluate(
        asset_type="stock",
        timestamp=timestamp,
        market_is_open=True,
        now=NOW
    )

    assert result["is_fresh"] is False
    assert result["can_trigger_alert"] is False


def test_stock_market_closed_does_not_trigger_alert():
    timestamp = (NOW - timedelta(days=2)).isoformat()

    result = MarketDataFreshness.evaluate(
        asset_type="stock",
        timestamp=timestamp,
        market_is_open=False,
        now=NOW
    )

    assert result["is_fresh"] is False
    assert result["can_trigger_alert"] is False
    assert result["reason"] == "market_closed"


def test_reject_future_timestamp():
    timestamp = (NOW + timedelta(minutes=5)).isoformat()

    with pytest.raises(
        ValueError,
        match="Market timestamp is in the future"
    ):
        MarketDataFreshness.evaluate(
            asset_type="crypto",
            timestamp=timestamp,
            now=NOW
        )


def test_reject_timestamp_without_timezone():
    with pytest.raises(
        ValueError,
        match="Market timestamp must include timezone"
    ):
        MarketDataFreshness.evaluate(
            asset_type="crypto",
            timestamp="2026-12-13T12:00:00",
            now=NOW
        )


def test_reject_unsupported_asset_type():
    with pytest.raises(
        ValueError,
        match="Unsupported asset type"
    ):
        MarketDataFreshness.evaluate(
            asset_type="forex",
            timestamp=NOW.isoformat(),
            now=NOW
        )
