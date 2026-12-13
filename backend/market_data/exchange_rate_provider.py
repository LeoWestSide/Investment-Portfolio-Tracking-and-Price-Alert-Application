
from datetime import datetime, timezone

from decimal import Decimal, InvalidOperation

import requests


class ExchangeRateProvider:
    BASE_URL = "https://api.coingecko.com/api/v3"

    def __init__(self, timeout=10):
        self.timeout = timeout
        self.session = requests.Session()

    @staticmethod
    def _to_decimal(value):
        try:
            result = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("Invalid exchange rate") from None

        if not result.is_finite() or result <= 0:
            raise ValueError("Exchange rate must be positive and finite")

        return result

    def get_usdt_to_usd(self):
        try:
            response = self.session.get(
                f"{self.BASE_URL}/simple/price",
                params={
                    "ids": "tether",
                    "vs_currencies": "usd",
                    "include_last_updated_at": "true"
                },
                timeout=self.timeout
            )
            response.raise_for_status()
            data = response.json()

        except requests.RequestException:
            raise RuntimeError("CoinGecko API request failed") from None

        except ValueError:
            raise RuntimeError("CoinGecko returned invalid JSON") from None

        try:
            tether_data = data["tether"]
            rate = self._to_decimal(tether_data["usd"])
            updated_at = int(tether_data["last_updated_at"])

            if updated_at <= 0:
                raise ValueError

            timestamp = datetime.fromtimestamp(
                updated_at,
                tz=timezone.utc
            ).isoformat()

        except (KeyError, TypeError, ValueError, OverflowError):
            raise ValueError("Invalid USDT/USD exchange rate data") from None

        return {
            "base_currency": "USDT",
            "quote_currency": "USD",
            "rate": rate,
            "timestamp": timestamp,
            "source": "coingecko"
        }
