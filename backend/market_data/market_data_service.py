from datetime import datetime, timezone
from decimal import Decimal

from backend.market_data.kraken_provider import KrakenProvider
from backend.market_data.normalizer import MarketDataNormalizer
from backend.market_data.freshness_validator import MarketDataFreshness


class MarketDataService:
    def __init__(self, kraken_provider=None):
        self.kraken = kraken_provider or KrakenProvider()

    @staticmethod
    def can_trigger_alert(
        asset_type,
        market_timestamp,
        market_is_open=True
    ):
        """
        Check whether market data is eligible to trigger alerts.
        Does not modify the LatestPrices data contract.
        """
        result = MarketDataFreshness.evaluate(
            asset_type=asset_type,
            timestamp=market_timestamp,
            market_is_open=market_is_open
        )

        return result["can_trigger_alert"]

    def get_crypto_price_usd(self, asset_id, symbol):
        """
        Get a direct USD crypto price from Kraken.
        Example: BTCUSDT -> XBTUSD
        """
        market_data = self.kraken.get_latest_price(symbol)

        if market_data["currency"] != "USD":
            raise ValueError("Kraken must return USD prices")

        normalized_data = {
            **market_data,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "source": "kraken"
        }

        return MarketDataNormalizer.normalize(
            asset_id=asset_id,
            symbol=symbol,
            asset_type="crypto",
            provider_data=normalized_data
        )