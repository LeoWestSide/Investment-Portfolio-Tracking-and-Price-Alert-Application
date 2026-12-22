"""Read-only AWS smoke check for the TV2 LatestPrices table."""

from __future__ import annotations

from datetime import timedelta
import os
import re
from typing import Callable, Mapping

import boto3
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError, PartialCredentialsError

from backend.portfolio.exceptions import MarketDataUnavailableError, MarketPriceError
from backend.portfolio.latest_prices import DynamoDBLatestPriceProvider


ASSETS = ("crypto:BTC", "crypto:ETH", "stock:AAPL", "stock:TSLA")
_TABLE_ARN = re.compile(
    r"^arn:[a-z0-9-]+:dynamodb:([a-z0-9-]+):(\d{12}):table/([A-Za-z0-9_.-]{3,255})$"
)


def _table_reference(environment: Mapping[str, str]) -> tuple[str, str | None]:
    reference = (
        environment.get("LATEST_PRICES_TABLE_ARN")
        or environment.get("LATEST_PRICES_TABLE")
        or ""
    ).strip()
    if not reference:
        raise ValueError("set LATEST_PRICES_TABLE_ARN or LATEST_PRICES_TABLE")
    match = _TABLE_ARN.fullmatch(reference)
    if match:
        return reference, match.group(2)
    if re.fullmatch(r"[A-Za-z0-9_.-]{3,255}", reference):
        return reference, None
    raise ValueError("LatestPrices table reference must be a table name or DynamoDB table ARN")


def _max_ages(environment: Mapping[str, str]) -> dict[str, timedelta]:
    result = {}
    for asset_type in ("stock", "crypto"):
        key = f"{asset_type.upper()}_MAX_AGE_SECONDS"
        try:
            seconds = int(environment[key])
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"set a positive {key} freshness limit") from error
        if seconds <= 0:
            raise ValueError(f"set a positive {key} freshness limit")
        result[asset_type] = timedelta(seconds=seconds)
    return result


def run_smoke(
    *,
    environ: Mapping[str, str] | None = None,
    session_factory: Callable[..., object] | None = None,
    emit: Callable[[str], object] = print,
) -> int:
    """Return 0 on four valid reads, 1 on data/read failures, or 2 if not ready."""
    environment = os.environ if environ is None else environ
    region = environment.get("AWS_REGION", "us-east-1")
    if region != "us-east-1":
        emit("Read-only smoke test requires AWS_REGION=us-east-1")
        return 2
    try:
        table_reference, table_account = _table_reference(environment)
        max_ages = _max_ages(environment)
    except ValueError as error:
        emit(f"Read-only smoke test not ready: {error}")
        return 2

    factory = session_factory or boto3.Session
    try:
        session = factory(region_name=region)
        identity = session.client("sts").get_caller_identity()
    except (NoCredentialsError, PartialCredentialsError):
        emit("AWS session unavailable: credentials are not configured; DynamoDB was not queried")
        return 2
    except ClientError as error:
        code = error.response.get("Error", {}).get("Code", "")
        if code in {"ExpiredToken", "ExpiredTokenException"}:
            emit("AWS session unavailable: token is expired; DynamoDB was not queried")
        else:
            emit("AWS STS identity unavailable; DynamoDB was not queried")
        return 2
    except BotoCoreError:
        emit("AWS STS identity unavailable; DynamoDB was not queried")
        return 2

    current_account = identity.get("Account")
    if not current_account:
        emit("AWS STS identity response incomplete; DynamoDB was not queried")
        return 2
    if table_account is None:
        emit("AWS STS identity available; table account comparison requires an ARN")
    elif current_account == table_account:
        emit("AWS STS identity available; LatestPrices table scope: same-account")
    else:
        emit("AWS STS identity available; LatestPrices table scope: cross-account")

    provider = DynamoDBLatestPriceProvider(
        session.resource("dynamodb").Table(table_reference),
        max_age_by_asset_type=max_ages,
    )
    failed = False
    for asset_id in ASSETS:
        try:
            provider.get_record(asset_id)
        except KeyError:
            emit(f"{asset_id}: missing price")
            failed = True
        except MarketDataUnavailableError as error:
            emit(f"{asset_id}: DynamoDB {error.reason}")
            if error.reason == "access_denied":
                emit(
                    "Check the caller's dynamodb:GetItem policy and the existing "
                    "LatestPrices resource policy; no policy was changed."
                )
            failed = True
        except MarketPriceError:
            emit(f"{asset_id}: invalid or stale LatestPrices record")
            failed = True

    if failed:
        emit("Read-only LatestPrices smoke test failed; no data was written")
        return 1
    emit("Read-only LatestPrices smoke test passed for all four assets; no data was written")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_smoke())
