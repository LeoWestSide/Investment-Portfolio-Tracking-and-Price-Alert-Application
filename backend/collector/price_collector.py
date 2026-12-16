import logging

from backend.market_data.market_data_service import MarketDataService
from backend.market_data.normalizer import MarketDataNormalizer
from backend.market_data.twelve_data_provider import TwelveDataProvider


logger = logging.getLogger(__name__)


class PriceCollector:
    ASSETS = {
        "stock:AAPL": {
            "symbol": "AAPL",
            "asset_type": "stock",
            "currency": "USD",
        },
        "stock:TSLA": {
            "symbol": "TSLA",
            "asset_type": "stock",
            "currency": "USD",
        },
        "crypto:BTC": {
            "symbol": "BTCUSDT",
            "asset_type": "crypto",
            "currency": "USD",
        },
        "crypto:ETH": {
            "symbol": "ETHUSDT",
            "asset_type": "crypto",
            "currency": "USD",
        },
    }

    def __init__(
        self,
        market_data_service=None,
        stock_provider=None,
        latest_prices_repo=None,
        price_history_repo=None,
    ):
        self.market_data = (
            market_data_service or MarketDataService()
        )
        self.stock_provider = (
            stock_provider or TwelveDataProvider()
        )
        self.latest_prices_repo = latest_prices_repo
        self.price_history_repo = price_history_repo

        if self.latest_prices_repo is None:
            raise ValueError("LatestPricesRepository is required")

        if self.price_history_repo is None:
            raise ValueError("PriceHistoryRepository is required")

    def _collect_stock(self, asset_id, config):
        symbol = config["symbol"]
        quote = self.stock_provider.get_latest_price(symbol)

        if quote.get("currency") != "USD":
            raise ValueError(
                f"Unsupported stock currency for {symbol}"
            )

        normalized = MarketDataNormalizer.normalize(
            asset_id=asset_id,
            symbol=symbol,
            asset_type="stock",
            provider_data=quote,
        )

        candles = self.stock_provider.get_historical_prices(
            symbol,
            interval="1day",
            outputsize=30,
        )

        return normalized, candles, "USD"

    def _collect_crypto(self, asset_id, config):
        symbol = config["symbol"]

        normalized = self.market_data.get_crypto_price_usd(
            asset_id,
            symbol,
        )

        candles = self.market_data.kraken.get_historical_prices(
            symbol,
            interval="1d",
            limit=30,
        )

        return normalized, candles, "USD"

    def collect_asset(self, asset_id, config):
        try:
            if config["asset_type"] == "stock":
                normalized, candles, history_currency = (
                    self._collect_stock(asset_id, config)
                )
            else:
                normalized, candles, history_currency = (
                    self._collect_crypto(asset_id, config)
                )

            saved = self.latest_prices_repo.save_price(normalized)

            history_candles = [
                {
                    **candle,
                    "currency": history_currency,
                }
                for candle in candles
            ]

            history_key = self.price_history_repo.save_history(
                asset_id,
                history_candles,
            )

            result = {
                "asset_id": asset_id,
                "latest_price_saved": saved,
                "history_saved": True,
                "history_key": history_key,
                "status": "SUCCESS",
            }

            if not saved:
                result["latest_price_status"] = (
                    "SKIPPED_OLDER_TIMESTAMP"
                )

            logger.info(
                "Price collection completed: asset_id=%s status=SUCCESS",
                asset_id,
            )

            return result

        except Exception as exc:
            logger.exception(
                "Price collection failed: asset_id=%s error=%s",
                asset_id,
                str(exc),
            )

            return {
                "asset_id": asset_id,
                "status": "FAILED",
                "error": str(exc),
            }

    def collect_all(self):
        results = []

        for asset_id, config in self.ASSETS.items():
            results.append(
                self.collect_asset(asset_id, config)
            )

        successful = sum(
            result["status"] == "SUCCESS"
            for result in results
        )

        return {
            "total": len(results),
            "successful": successful,
            "failed": len(results) - successful,
            "results": results,
        }
