
import os

import boto3

from backend.collector.price_collector import PriceCollector
from backend.market_data.market_data_service import MarketDataService
from backend.market_data.twelve_data_provider import TwelveDataProvider
from backend.storage.latest_prices_repo import LatestPricesRepository
from backend.storage.price_history_repo import PriceHistoryRepository


def build_price_collector():
    region = os.getenv("AWS_REGION", "us-east-1")

    latest_prices_table_name = os.getenv(
        "LATEST_PRICES_TABLE",
        "LatestPrices",
    )

    price_history_bucket = os.getenv("PRICE_HISTORY_BUCKET")

    if not price_history_bucket:
        raise ValueError("PRICE_HISTORY_BUCKET is required")

    dynamodb = boto3.resource(
        "dynamodb",
        region_name=region,
    )

    s3 = boto3.client(
        "s3",
        region_name=region,
    )

    latest_prices_repo = LatestPricesRepository(
        table=dynamodb.Table(latest_prices_table_name),
    )

    price_history_repo = PriceHistoryRepository(
        s3_client=s3,
        bucket_name=price_history_bucket,
    )

    market_data_service = MarketDataService()
    stock_provider = TwelveDataProvider()

    return PriceCollector(
        market_data_service=market_data_service,
        stock_provider=stock_provider,
        latest_prices_repo=latest_prices_repo,
        price_history_repo=price_history_repo,
    )

