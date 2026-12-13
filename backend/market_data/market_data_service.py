
from datetime import datetime, timezone
from decimal import Decimal

from backend.market_data.binance_provider import BinanceProvider
from backend.market_data.exchange_rate_provider import ExchangeRateProvider
from backend.market_data.normalizer import MarketDataNormalizer
from backend.market_data.freshness_validator import MarketDataFreshness


class MarketDataService:
    MAX_RATE_AGE_SECONDS = 300

    def __init__(
        self,
        binance_provider=None,
        exchange_rate_provider=None
    ):
        self.binance = binance_provider or BinanceProvider()
        self.exchange_rate = (
            exchange_rate_provider or ExchangeRateProvider()
        )

    @staticmethod
    def _parse_timestamp(value):
        try:
            timestamp = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )
        except (ValueError, AttributeError):
            raise ValueError("Invalid exchange rate timestamp") from None

        if timestamp.tzinfo is None:
            raise ValueError(
                "Exchange rate timestamp must include timezone"
            )

        return timestamp.astimezone(timezone.utc)

    def _validate_rate_freshness(self, rate_data):
        rate_timestamp = self._parse_timestamp(rate_data["timestamp"])
        now = datetime.now(timezone.utc)

        age = (now - rate_timestamp).total_seconds()

        if age < 0:
            raise ValueError(
                "Exchange rate timestamp is in the future"
            )

        if age > self.MAX_RATE_AGE_SECONDS:
            raise ValueError("Exchange rate is stale")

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
        Get a Binance crypto price and convert USDT to USD.
        Example: BTCUSDT -> USD
        """
        market_data = self.binance.get_latest_price(symbol)
        rate_data = self.exchange_rate.get_usdt_to_usd()

        self._validate_rate_freshness(rate_data)

        if (
            rate_data["base_currency"] != "USDT"
            or rate_data["quote_currency"] != "USD"
        ):
            raise ValueError(
                "Unsupported exchange rate currency pair"
            )

        crypto_price_usdt = Decimal(str(market_data["price"]))
        usdt_to_usd = Decimal(str(rate_data["rate"]))

        if (
            not crypto_price_usdt.is_finite()
            or crypto_price_usdt <= 0
        ):
            raise ValueError("Invalid crypto price")

        converted_price_usd = crypto_price_usdt * usdt_to_usd

        normalized_data = {
            **market_data,
            "price": converted_price_usd,
            "currency": "USD",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "source": "binance+coingecko"
        }

        return MarketDataNormalizer.normalize(
            asset_id=asset_id,
            symbol=symbol,
            asset_type="crypto",
            provider_data=normalized_data
        )
