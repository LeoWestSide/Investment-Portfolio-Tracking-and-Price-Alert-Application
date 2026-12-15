
import os
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import requests
from dotenv import load_dotenv


class TwelveDataProvider:
    """
    Provider for stock market data using Twelve Data API.
    """

    def __init__(self, timeout=10):
        load_dotenv()

        self.api_key = os.getenv("TWELVE_DATA_API_KEY")
        self.base_url = os.getenv(
            "TWELVE_DATA_BASE_URL",
            "https://api.twelvedata.com"
        ).rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()

        if not self.api_key or self.api_key == "your_api_key_here":
            raise ValueError("Twelve Data API key is not configured")

    @staticmethod
    def _to_decimal(value):
        try:
            result = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("Invalid numeric value from Twelve Data") from None

        if not result.is_finite():
            raise ValueError("Invalid numeric value from Twelve Data")

        return result

    def _request(self, endpoint, params):
        request_params = {
            **params,
            "apikey": self.api_key
        }

        try:
            response = self.session.get(
                f"{self.base_url}/{endpoint}",
                params=request_params,
                timeout=self.timeout
            )
            response.raise_for_status()
            data = response.json()

        except requests.RequestException:
            raise RuntimeError("Twelve Data API request failed") from None

        except ValueError:
            raise RuntimeError("Twelve Data returned invalid JSON") from None

        if not isinstance(data, dict):
            raise ValueError("Invalid response received from Twelve Data")

        if data.get("status") == "error" or "code" in data and "message" in data:
            raise RuntimeError("Twelve Data API returned an error")

        return data

    @staticmethod
    def _to_utc(datetime_value, exchange_timezone="UTC"):
        parsed = datetime.fromisoformat(datetime_value)

        if parsed.tzinfo is None:
            if exchange_timezone.upper() in {"UTC", "ETC/UTC", "GMT"}:
                parsed = parsed.replace(tzinfo=timezone.utc)
            else:
                try:
                    parsed = parsed.replace(
                        tzinfo=ZoneInfo(exchange_timezone)
                    )
                except (ZoneInfoNotFoundError, ValueError):
                    raise ValueError("Invalid exchange timezone") from None

        return parsed.astimezone(timezone.utc).isoformat()

    def get_latest_price(self, symbol):
        """
        Get the latest stock quote.

        Example: AAPL
        """

        symbol = symbol.upper().strip()

        if not symbol:
            raise ValueError("Symbol cannot be empty")

        data = self._request(
            "quote",
            {"symbol": symbol}
        )

        if "close" not in data or "timestamp" not in data:
            raise ValueError("Incomplete quote data from Twelve Data")

        price = self._to_decimal(data["close"])

        if price <= 0:
            raise ValueError("Price must be positive")

        market_timestamp = datetime.fromtimestamp(
            int(data["timestamp"]),
            tz=timezone.utc
        ).isoformat()

        return {
            "symbol": data.get("symbol", symbol),
            "price": price,
            "currency": data.get("currency", "USD"),
            "timestamp": market_timestamp,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "source": "twelvedata"
        }

    def get_historical_prices(
        self,
        symbol,
        interval="1day",
        outputsize=30
    ):
        """
        Get historical OHLCV data.

        Examples:
            AAPL, 1day, 30
            TSLA, 1h, 24
        """

        symbol = symbol.upper().strip()

        if not symbol:
            raise ValueError("Symbol cannot be empty")

        supported_intervals = {
            "1min", "5min", "15min", "30min",
            "45min", "1h", "2h", "4h",
            "8h", "1day", "1week", "1month"
        }

        if interval not in supported_intervals:
            raise ValueError("Unsupported Twelve Data interval")

        if (
            not isinstance(outputsize, int)
            or isinstance(outputsize, bool)
            or not 1 <= outputsize <= 5000
        ):
            raise ValueError("Outputsize must be between 1 and 5000")

        data = self._request(
            "time_series",
            {
                "symbol": symbol,
                "interval": interval,
                "outputsize": outputsize,
                "timezone": "UTC"
            }
        )

        values = data.get("values")

        if not isinstance(values, list):
            raise ValueError("Invalid historical data from Twelve Data")

        # API request explicitly asks Twelve Data to return timestamps in UTC.
        response_timezone = "UTC"

        results = []

        for candle in values:
            try:
                timestamp = self._to_utc(
                    candle["datetime"],
                    response_timezone
                )

                open_price = self._to_decimal(candle["open"])
                high_price = self._to_decimal(candle["high"])
                low_price = self._to_decimal(candle["low"])
                close_price = self._to_decimal(candle["close"])

                volume_value = candle.get("volume")
                volume = (
                    self._to_decimal(volume_value)
                    if volume_value is not None
                    else None
                )

                if min(
                    open_price,
                    high_price,
                    low_price,
                    close_price
                ) <= 0:
                    raise ValueError("Historical prices must be positive")

                results.append({
                    "timestamp": timestamp,
                    "open": open_price,
                    "high": high_price,
                    "low": low_price,
                    "close": close_price,
                    "volume": volume
                })

            except (KeyError, TypeError):
                raise ValueError(
                    "Invalid historical candle from Twelve Data"
                ) from None

        return results
