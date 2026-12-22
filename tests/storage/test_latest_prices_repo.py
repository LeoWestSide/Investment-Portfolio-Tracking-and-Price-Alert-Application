
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock

import pytest
from boto3.dynamodb.conditions import Attr

from backend.storage.latest_prices_repo import (
    LatestPricesRepository,
)


@pytest.fixture
def mock_table():
    table = MagicMock()
    table.meta.client.exceptions.ConditionalCheckFailedException = (
        type("ConditionalCheckFailedException", (Exception,), {})
    )
    return table


@pytest.fixture
def repository(mock_table):
    return LatestPricesRepository(mock_table)


@pytest.fixture
def valid_price():
    return {
        "asset_id": "crypto:BTC",
        "symbol": "BTCUSDT",
        "asset_type": "crypto",
        "price": Decimal("50000.123456"),
        "currency": "USD",
        "timestamp": "2026-12-14T10:00:00+00:00",
        "fetched_at": "2026-12-14T10:00:05+00:00",
        "source": "binance+coingecko",
    }


def test_save_price_success(repository, mock_table, valid_price):
    result = repository.save_price(valid_price)

    assert result is True
    mock_table.put_item.assert_called_once()

    saved_item = mock_table.put_item.call_args.kwargs["Item"]
    assert saved_item["price"] == Decimal("50000.123456")


def test_save_price_uses_conditional_expression(
    repository, mock_table, valid_price
):
    repository.save_price(valid_price)

    condition = mock_table.put_item.call_args.kwargs[
        "ConditionExpression"
    ]

    assert condition is not None


def test_save_price_rejects_older_data(
    repository, mock_table, valid_price
):
    exception_class = (
        mock_table.meta.client.exceptions.ConditionalCheckFailedException
    )
    mock_table.put_item.side_effect = exception_class()

    result = repository.save_price(valid_price)

    assert result is False


def test_get_price_success(repository, mock_table, valid_price):
    expected = repository._validate_item(valid_price)
    mock_table.get_item.return_value = {"Item": expected}

    result = repository.get_price("crypto:BTC")

    assert result == expected
    mock_table.get_item.assert_called_once_with(
        Key={"asset_id": "crypto:BTC"}
    )


def test_get_price_not_found(repository, mock_table):
    mock_table.get_item.return_value = {}

    result = repository.get_price("crypto:BTC")

    assert result is None


@pytest.mark.parametrize(
    "price",
    [
        Decimal("0"),
        Decimal("-10"),
        Decimal("NaN"),
        Decimal("Infinity"),
    ],
)
def test_save_price_rejects_invalid_price(
    repository, mock_table, valid_price, price
):
    valid_price["price"] = price

    with pytest.raises(ValueError):
        repository.save_price(valid_price)

    mock_table.put_item.assert_not_called()


def test_save_price_rejects_invalid_asset_type(
    repository, mock_table, valid_price
):
    valid_price["asset_type"] = "forex"

    with pytest.raises(ValueError):
        repository.save_price(valid_price)

    mock_table.put_item.assert_not_called()


def test_save_price_rejects_non_usd_currency(
    repository, mock_table, valid_price
):
    valid_price["currency"] = "USDT"

    with pytest.raises(ValueError):
        repository.save_price(valid_price)

    mock_table.put_item.assert_not_called()


def test_save_price_rejects_timestamp_without_timezone(
    repository, mock_table, valid_price
):
    valid_price["timestamp"] = "2026-12-14T10:00:00"

    with pytest.raises(ValueError):
        repository.save_price(valid_price)

    mock_table.put_item.assert_not_called()


def test_get_price_rejects_empty_asset_id(repository, mock_table):
    with pytest.raises(ValueError):
        repository.get_price("")

    mock_table.get_item.assert_not_called()


def test_get_price_validates_full_contract_and_requested_asset_id(
    repository, mock_table, valid_price
):
    mock_table.get_item.return_value = {
        "Item": {**valid_price, "asset_id": "crypto:ETH"}
    }

    with pytest.raises(ValueError, match="does not match requested key"):
        repository.get_price("crypto:BTC")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("price", Decimal("NaN")),
        ("currency", "EUR"),
        ("timestamp", "2026-12-14T10:00:00"),
        ("fetched_at", "not-a-timestamp"),
    ],
)
def test_get_price_rejects_invalid_contract_fields(
    repository, mock_table, valid_price, field, value
):
    mock_table.get_item.return_value = {
        "Item": {**valid_price, field: value}
    }

    with pytest.raises(ValueError):
        repository.get_price("crypto:BTC")
