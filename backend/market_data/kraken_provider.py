from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

import requests


class KrakenProvider:
    BASE_URL = "https://api.kraken.com/0/public"

    PAIR_MAPPING = {
        "BTCUSDT": "XBTUSD",
        "ETHUSDT": "ETHUSD",
        "BTCUSD": "XBTUSD",
        "ETHUSD": "ETHUSD",
    }

    def __init__(self, timeout=10):
        self.timeout = timeout
        self.session = requests.Session()

    @staticmethod
    def _to_decimal(value):
        try:
            result = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("Invalid numeric value from Kraken") from None

        if not result.is_finite():
            raise ValueError("Invalid numeric value from Kraken")

        return result

    @classmethod
    def _get_pair(cls, symbol):
        symbol = symbol.upper().strip()

        if not symbol:
            raise ValueError("Symbol cannot be empty")

        pair = cls.PAIR_MAPPING.get(symbol)

        if pair is None:
            raise ValueError("Unsupported Kraken trading pair")

        return pair

    def _request(self, endpoint, params):
        try:
            response = self.session.get(
                f"{self.BASE_URL}/{endpoint}",
                params=params,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()

        except requests.RequestException:
            raise RuntimeError("Kraken API request failed") from None

        if not isinstance(data, dict):
            raise ValueError("Invalid response received from Kraken")

        if data.get("error"):
            raise RuntimeError("Kraken API returned an error")

        result = data.get("result")

        if not isinstance(result, dict):
            raise ValueError("Invalid result received from Kraken")

        return result

    @staticmethod
    def _get_result_value(result):
        values = [
            value
            for key, value in result.items()
            if key != "last"
        ]

        if len(values) != 1:
            raise ValueError("Unexpected Kraken response format")

        return values[0]

    def get_latest_price(self, symbol):
        pair = self._get_pair(symbol)

        result = self._request(
            "Ticker",
            {"pair": pair},
        )

        try:
            ticker = self._get_result_value(result)
            price = self._to_decimal(ticker["c"][0])

            if price <= 0:
                raise ValueError("Invalid price received from Kraken")

        except (KeyError, IndexError, TypeError):
            raise ValueError("Invalid ticker data received from Kraken") from None

        now = datetime.now(timezone.utc).isoformat()

        return {
            "symbol": symbol.upper().strip(),
            "price": price,
            "currency": "USD",
            "timestamp": now,
            "fetched_at": now,
            "source": "kraken",
        }

    def get_historical_prices(self, symbol, interval="1d", limit=30):
        pair = self._get_pair(symbol)

        if interval != "1d":
            raise ValueError("Only 1d interval is supported")

        if (
            not isinstance(limit, int)
            or isinstance(limit, bool)
            or not 1 <= limit <= 720
        ):
            raise ValueError("Limit must be between 1 and 720")

        result = self._request(
            "OHLC",
            {
                "pair": pair,
                "interval": 1440,
            },
        )

        candles = self._get_result_value(result)

        if not isinstance(candles, list):
            raise ValueError("Invalid historical data received from Kraken")

        results = []

        try:
            for candle in candles[-limit:]:
                results.append({
                    "timestamp": datetime.fromtimestamp(
                        int(candle[0]),
                        tz=timezone.utc,
                    ).isoformat(),
                    "open": self._to_decimal(candle[1]),
                    "high": self._to_decimal(candle[2]),
                    "low": self._to_decimal(candle[3]),
                    "close": self._to_decimal(candle[4]),
                    "volume": self._to_decimal(candle[6]),
                })

        except (IndexError, TypeError, ValueError, OverflowError):
            raise ValueError(
                "Invalid historical candle received from Kraken"
            ) from None

        if not results:
            raise ValueError("No historical candles received from Kraken")

        return results
