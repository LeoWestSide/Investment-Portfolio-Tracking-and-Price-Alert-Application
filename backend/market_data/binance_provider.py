from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

import requests


class BinanceProvider:
    BASE_URL = "https://api.binance.com"

    def __init__(self, timeout=10):
        self.timeout = timeout
        self.session = requests.Session()

    @staticmethod
    def _to_decimal(value):
        try:
            result = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("Invalid numeric value from Binance") from None

        if not result.is_finite():
            raise ValueError("Invalid numeric value from Binance")

        return result

    @staticmethod
    def _get_quote_currency(symbol):
        supported_quotes = ("USDT", "USDC", "FDUSD", "BTC", "ETH", "BNB")

        for currency in supported_quotes:
            if symbol.endswith(currency):
                return currency

        raise ValueError("Unsupported quote currency")

    def get_latest_price(self, symbol):
        """
        Get the latest trade price and exchange timestamp.
        Example: BTCUSDT
        """
        symbol = symbol.upper().strip()

        if not symbol:
            raise ValueError("Symbol cannot be empty")

        currency = self._get_quote_currency(symbol)
        url = f"{self.BASE_URL}/api/v3/trades"

        try:
            response = self.session.get(
                url,
                params={
                    "symbol": symbol,
                    "limit": 1
                },
                timeout=self.timeout
            )
            response.raise_for_status()
            data = response.json()

        except requests.RequestException:
            raise RuntimeError("Binance API request failed") from None

        if not isinstance(data, list) or not data:
            raise ValueError("Invalid trade data received from Binance")

        try:
            trade = data[0]

            price = self._to_decimal(trade["price"])
            trade_time = int(trade["time"])

            if price <= 0 or trade_time <= 0:
                raise ValueError("Invalid trade data from Binance")

            market_timestamp = datetime.fromtimestamp(
                trade_time / 1000,
                tz=timezone.utc
            ).isoformat()

        except (KeyError, TypeError, ValueError, OverflowError):
            raise ValueError("Invalid trade data received from Binance") from None

        return {
            "symbol": symbol,
            "price": price,
            "currency": currency,
            "timestamp": market_timestamp,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "source": "binance"
        }

    def get_historical_prices(self, symbol, interval="1d", limit=30):
        """
        Get historical candlestick data from Binance.
        """
        symbol = symbol.upper().strip()

        if not symbol:
            raise ValueError("Symbol cannot be empty")

        if interval not in {
            "1m", "5m", "15m", "30m",
            "1h", "4h", "1d", "1w", "1M"
        }:
            raise ValueError("Unsupported Binance interval")

        if not isinstance(limit, int) or isinstance(limit, bool):
            raise ValueError("Limit must be an integer")

        if not 1 <= limit <= 1000:
            raise ValueError("Limit must be between 1 and 1000")

        url = f"{self.BASE_URL}/api/v3/klines"

        try:
            response = self.session.get(
                url,
                params={
                    "symbol": symbol,
                    "interval": interval,
                    "limit": limit
                },
                timeout=self.timeout
            )
            response.raise_for_status()
            data = response.json()

        except requests.RequestException:
            raise RuntimeError("Binance historical request failed") from None

        if not isinstance(data, list):
            raise ValueError("Invalid historical data received from Binance")

        results = []

        try:
            for candle in data:
                results.append({
                    "timestamp": datetime.fromtimestamp(
                        int(candle[0]) / 1000,
                        tz=timezone.utc
                    ).isoformat(),
                    "open": self._to_decimal(candle[1]),
                    "high": self._to_decimal(candle[2]),
                    "low": self._to_decimal(candle[3]),
                    "close": self._to_decimal(candle[4]),
                    "volume": self._to_decimal(candle[5])
                })

        except (IndexError, TypeError, ValueError, OverflowError):
            raise ValueError(
                "Invalid historical candle received from Binance"
            ) from None

        return results