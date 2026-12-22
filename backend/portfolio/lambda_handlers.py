"""AWS Lambda entry points for the TV1 portfolio API and scheduled snapshots."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import logging
import os
import re
from time import perf_counter

import boto3
from botocore.exceptions import ClientError

from .accounts import DynamoDBPortfolioAccountRepository
from .api import handler
from .exceptions import MarketDataUnavailableError, MarketPriceError, ValidationError
from .latest_prices import DynamoDBLatestPriceProvider
from .service import PortfolioService
from .snapshots import (
    DynamoDBSnapshotRepository,
    SnapshotAlreadyExists,
    create_portfolio_snapshot,
)


logger = logging.getLogger()
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))
_api_handler = None
_snapshot_dependencies = None


def _configured_ages() -> dict[str, timedelta]:
    return {
        "stock": timedelta(seconds=int(os.environ["STOCK_MAX_AGE_SECONDS"])),
        "crypto": timedelta(seconds=int(os.environ["CRYPTO_MAX_AGE_SECONDS"])),
    }


def _latest_prices_table_reference() -> str:
    reference = (
        os.getenv("LATEST_PRICES_TABLE_ARN")
        or os.getenv("LATEST_PRICES_TABLE")
        or ""
    ).strip()
    arn_match = re.fullmatch(
        r"arn:[a-z0-9-]+:dynamodb:([a-z0-9-]+):\d{12}:table/[A-Za-z0-9_.-]{3,255}",
        reference,
    )
    if arn_match:
        configured_region = os.getenv("AWS_REGION")
        if configured_region and arn_match.group(1) != configured_region:
            raise ValidationError("LatestPrices table ARN region does not match AWS_REGION")
        return reference
    if re.fullmatch(r"[A-Za-z0-9_.-]{3,255}", reference):
        return reference
    raise ValidationError("LATEST_PRICES_TABLE or LATEST_PRICES_TABLE_ARN must identify a table")


def _build_api_handler():
    dynamodb = boto3.resource("dynamodb", region_name=os.getenv("AWS_REGION"))
    client = boto3.client("dynamodb", region_name=os.getenv("AWS_REGION"))
    repository = DynamoDBPortfolioAccountRepository(
        client,
        portfolios_table=os.environ["PORTFOLIOS_TABLE"],
        transactions_table=os.environ["TRANSACTIONS_TABLE"],
        owner_index=os.getenv("PORTFOLIO_OWNER_INDEX", "OwnerPortfoliosIndex"),
    )
    service = PortfolioService(
        repository,
        DynamoDBSnapshotRepository(dynamodb.Table(os.environ["PORTFOLIO_SNAPSHOTS_TABLE"])),
    )
    provider = DynamoDBLatestPriceProvider(
        dynamodb.Table(_latest_prices_table_reference()),
        max_age_by_asset_type=_configured_ages(),
    )
    api_handler = handler(
        service,
        price_provider=provider,
        price_max_age_by_asset={},
    )
    return api_handler


def lambda_handler(event, context):
    """API Gateway proxy entry point with privacy-safe structured request logs."""
    global _api_handler
    started = perf_counter()
    request_context = event.get("requestContext") or {}
    request_id = getattr(context, "aws_request_id", None)
    if not request_id and isinstance(request_context, dict):
        request_id = request_context.get("requestId")
    method = (event.get("httpMethod") or
              (request_context.get("http", {}).get("method")
               if isinstance(request_context, dict) else None) or "UNKNOWN")
    path = event.get("rawPath") or event.get("path") or ""
    path_root = next((part for part in str(path).split("/") if part), "root")
    if _api_handler is None:
        _api_handler = _build_api_handler()
    response = _api_handler(event, context)
    status = int(response.get("statusCode", 500))
    logger.info(json.dumps({
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "request_id": request_id,
        "operation": f"{method} /{path_root}",
        "duration_ms": round((perf_counter() - started) * 1000, 2),
        "http_status": status,
        "error_category": _error_category(status),
    }, separators=(",", ":")))
    return response


def snapshot_lambda_handler(event, context):
    """Create one scheduled snapshot for each currently readable portfolio.

    The invocation is idempotent by (portfolio_id, UTC snapshot timestamp).
    Missing/stale prices skip that portfolio and do not stop later portfolios.
    """
    global _snapshot_dependencies
    started = perf_counter()
    if _snapshot_dependencies is None:
        _snapshot_dependencies = _build_snapshot_dependencies()
    repository, snapshots, provider = _snapshot_dependencies
    now = _scheduled_time(event)
    outcomes = {"created": 0, "already_exists": 0, "skipped": 0}
    for account in repository.list_portfolios():
        if not account.holdings:
            outcomes["skipped"] += 1
            continue
        prices: dict[str, Decimal] = {}
        currencies: dict[str, str] = {}
        quote_times: list[datetime] = []
        try:
            for asset_id in account.holdings:
                quote = provider.get_record(asset_id)
                prices[asset_id] = quote.price
                currencies[asset_id] = quote.currency
                quote_times.extend((quote.timestamp, quote.fetched_at))
            if any(quote_time > now for quote_time in quote_times):
                raise MarketPriceError("quote timestamp is after scheduled snapshot time")
            snapshot = create_portfolio_snapshot(
                account.portfolio_id,
                account.holdings,
                prices,
                timestamp=now,
                currencies=currencies,
                portfolio_currency=account.currency,
            )
            snapshots.add(snapshot)
            outcomes["created"] += 1
        except KeyError:
            outcomes["skipped"] += 1
            logger.warning(json.dumps({
                "operation": "snapshot", "outcome": "missing_price",
            }))
        except MarketDataUnavailableError:
            raise
        except MarketPriceError:
            outcomes["skipped"] += 1
            logger.warning(json.dumps({
                "operation": "snapshot", "outcome": "ineligible_price",
            }))
        except ValidationError:
            outcomes["skipped"] += 1
            logger.warning(json.dumps({
                "operation": "snapshot", "outcome": "invalid_portfolio_data",
            }))
        except SnapshotAlreadyExists:
            outcomes["already_exists"] += 1
            continue
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                outcomes["already_exists"] += 1
                continue
            raise
    logger.info(json.dumps({
        "request_id": getattr(context, "aws_request_id", None),
        "operation": "scheduled_snapshot", "outcomes": outcomes,
        "duration_ms": round((perf_counter() - started) * 1000, 2),
        "http_status": 200,
    }, separators=(",", ":")))
    return {"statusCode": 200, "outcomes": outcomes}


def _build_snapshot_dependencies():
    region = os.getenv("AWS_REGION")
    dynamodb = boto3.resource("dynamodb", region_name=region)
    client = boto3.client("dynamodb", region_name=region)
    repository = DynamoDBPortfolioAccountRepository(
        client,
        portfolios_table=os.environ["PORTFOLIOS_TABLE"],
        transactions_table=os.environ["TRANSACTIONS_TABLE"],
        owner_index=os.getenv("PORTFOLIO_OWNER_INDEX", "OwnerPortfoliosIndex"),
    )
    snapshots = DynamoDBSnapshotRepository(
        dynamodb.Table(os.environ["PORTFOLIO_SNAPSHOTS_TABLE"])
    )
    provider = DynamoDBLatestPriceProvider(
        dynamodb.Table(_latest_prices_table_reference()),
        max_age_by_asset_type=_configured_ages(),
    )
    return repository, snapshots, provider


def _scheduled_time(event) -> datetime:
    value = event.get("time") if isinstance(event, dict) else None
    if not value:
        return datetime.now(timezone.utc)
    try:
        timestamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError("scheduled event time must be ISO-8601") from error
    if timestamp.utcoffset() is None or timestamp.utcoffset().total_seconds() != 0:
        raise ValueError("scheduled event time must use UTC")
    return timestamp


def _error_category(status: int) -> str | None:
    if status < 400:
        return None
    if status == 401 or status == 403:
        return "authorization"
    if status == 409:
        return "conflict"
    if status == 503:
        return "dependency"
    if status >= 500:
        return "server"
    return "validation"
