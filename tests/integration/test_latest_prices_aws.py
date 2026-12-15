
import os
from decimal import Decimal

import boto3
import pytest

from backend.storage.latest_prices_repo import LatestPricesRepository


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_AWS_INTEGRATION_TESTS") != "1",
    reason="AWS integration tests are disabled",
)


def test_latest_prices_repository_with_real_dynamodb():
    region = os.getenv("AWS_REGION", "us-east-1")
    table_name = os.getenv("DYNAMODB_LATEST_PRICES_TABLE", "LatestPrices")
    asset_id = "crypto:INTEGRATION_TEST_ETH"

    dynamodb = boto3.resource("dynamodb", region_name=region)
    table = dynamodb.Table(table_name)
    repository = LatestPricesRepository(table)

    table.load()
    assert table.table_status == "ACTIVE"

    existing = repository.get_price(asset_id)
    assert existing is None, (
        f"Test asset already exists: {asset_id}. "
        "Refusing to overwrite existing data."
    )

    base_item = {
        "asset_id": asset_id,
        "symbol": "ETH",
        "asset_type": "crypto",
        "price": Decimal("3500.75"),
        "currency": "USD",
        "timestamp": "2026-12-14T14:00:00Z",
        "fetched_at": "2026-12-14T14:00:05Z",
        "source": "aws-integration-test",
    }

    try:
        # 1. Save initial price
        assert repository.save_price(base_item) is True

        # 2. Read saved price
        saved = repository.get_price(asset_id)
        assert saved is not None
        assert saved["price"] == Decimal("3500.75")
        assert saved["timestamp"] == "2026-12-14T14:00:00.000000Z"

        # 3. Reject an older price
        older_item = {
            **base_item,
            "price": Decimal("3000.00"),
            "timestamp": "2026-12-14T13:59:00Z",
            "fetched_at": "2026-12-14T13:59:05Z",
        }

        assert repository.save_price(older_item) is False

        unchanged = repository.get_price(asset_id)
        assert unchanged["price"] == Decimal("3500.75")
        assert unchanged["timestamp"] == "2026-12-14T14:00:00.000000Z"

        # 4. Accept a newer price
        newer_item = {
            **base_item,
            "price": Decimal("3600.50"),
            "timestamp": "2026-12-14T14:01:00Z",
            "fetched_at": "2026-12-14T14:01:05Z",
        }

        assert repository.save_price(newer_item) is True

        updated = repository.get_price(asset_id)
        assert updated["price"] == Decimal("3600.50")
        assert updated["timestamp"] == "2026-12-14T14:01:00.000000Z"

    finally:
        table.delete_item(Key={"asset_id": asset_id})
