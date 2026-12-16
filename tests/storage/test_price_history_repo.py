import json
from decimal import Decimal
from unittest.mock import Mock

import pytest

from backend.storage.price_history_repo import PriceHistoryRepository


@pytest.fixture
def s3():
    return Mock()


@pytest.fixture
def repo(s3):
    return PriceHistoryRepository(
        s3_client=s3,
        bucket_name="test-price-history"
    )


def test_init_requires_bucket_name(s3):
    with pytest.raises(ValueError):
        PriceHistoryRepository(s3, "")


def test_save_history_success(repo, s3):
    candles = [
        {
            "timestamp": "2026-12-16T00:00:00+00:00",
            "open": Decimal("100.25"),
            "high": Decimal("105.50"),
            "low": Decimal("99.75"),
            "close": Decimal("104.00"),
            "volume": Decimal("1234.56")
        }
    ]

    object_key = repo.save_history("stock:AAPL", candles)

    assert object_key.startswith(
        "price-history/stock:AAPL/"
    )
    assert object_key.endswith(".json")

    s3.put_object.assert_called_once()

    kwargs = s3.put_object.call_args.kwargs

    assert kwargs["Bucket"] == "test-price-history"
    assert kwargs["Key"] == object_key
    assert kwargs["ContentType"] == "application/json"

    payload = json.loads(kwargs["Body"].decode("utf-8"))

    assert payload["asset_id"] == "stock:AAPL"
    assert len(payload["candles"]) == 1
    assert payload["candles"][0]["close"] == "104.00"


@pytest.mark.parametrize(
    "asset_id",
    ["", None, "stock/AAPL", "stock\\AAPL"]
)
def test_save_history_rejects_invalid_asset_id(repo, asset_id):
    with pytest.raises(ValueError):
        repo.save_history(asset_id, [{"close": Decimal("100")} ])


@pytest.mark.parametrize(
    "candles",
    [[], None, {}, "invalid"]
)
def test_save_history_rejects_invalid_candles(repo, candles):
    with pytest.raises(ValueError):
        repo.save_history("stock:AAPL", candles)


def test_json_default_rejects_unsupported_type():
    with pytest.raises(TypeError):
        PriceHistoryRepository._json_default(object())
