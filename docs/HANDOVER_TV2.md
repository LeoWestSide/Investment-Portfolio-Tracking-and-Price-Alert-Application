# Week 3 handover — TV1 Portfolio and TV2 Market Data/Alerts

Updated: 2026-12-22. Integration branch: integration/week-3.

## Shared LatestPrices contract

TV2 supplied LatestPrices as a DynamoDB table with partition key asset_id (String) and no sort key. Required attributes are asset_id, asset_type, currency, price (DynamoDB Number), source, symbol, timestamp, and fetched_at. The supplied canonical assets are crypto:BTC, crypto:ETH, stock:AAPL, and stock:TSLA. The table name or ARN is configured at runtime through LATEST_PRICES_TABLE or LATEST_PRICES_TABLE_ARN. The account-specific ARN is intentionally omitted here.

TV1's Portfolio adapter reads only by exact asset_id using GetItem with ConsistentRead=True. It retains price as Decimal, validates key/type/symbol, USD currency, positive finite price, and UTC timestamps, and uses fetched_at for its freshness limit. A missing or invalid quote fails closed; no value is synthesized as zero. Dashboard valuation, realized/unrealized P&L, unrealized ROI, and Portfolio Snapshot use this adapter.

TV2's LatestPricesRepository also reads by exact asset_id and validates the supplied schema. Alert evaluation checks both fetched_at record freshness and timestamp market-data freshness. That repository currently leaves ConsistentRead at its DynamoDB default. Confirm with TV2 whether strong consistency is required for the alert path.

## Portfolio read adapter boundary

TV1 provides backend/portfolio/read_adapter.py. Construct PortfolioReadAdapter with the TV1 account repository, then call get_portfolio(owner_id=..., portfolio_id=...) or get_holding(owner_id=..., portfolio_id=..., asset_id=...). It rejects missing portfolios, absent or mismatched owners, and missing open holdings. The adapter has local ownership tests, but TV2's AlertEvaluationService does not yet invoke it. Portfolio-scoped alert authorization is not end-to-end integrated, and the AWS role permissions are unverified.

## Merged source and test results

The integration branch starts at origin/main 50a7efb209ae7d12076988c4a8a79c875a0c7d47. TV1 origin/feature/portfolio at 8547fcd37f9dd803978f168eedcf15a5d964a912 was merged by a1829693c6980f0fbfa6c5b77840d38ec5da981f. TV2 origin/feature/market-alert at ce3f88c76d00a24a757ded87bee2dd677ceb8947 was merged by 77dd0c55a03c5c7eb654cad74d68e598171c4a50. Four shared-file conflicts were reconciled manually; histories remain intact.

The combined suite passed 483 tests, skipped 1 opt-in live AWS test, and reported 82% branch-aware backend coverage. Integration tests passed 11 with the same 1 AWS skip. Contract fixtures cover all four assets; system fixtures exercise a multi-asset portfolio and asset-scoped alert flow. DynamoDB, S3, and SNS are represented by local fakes.

## Work remaining

- Obtain an approved AWS session, verify STS identity/account alignment, and perform the read-only LatestPrices smoke test. No such live test was possible in this session.
- Agree and verify runtime IAM/resource-policy permissions; this work did not modify them.
- Connect TV2 evaluation to TV1's owner-scoped Portfolio adapter for portfolio rules.
- TV2's alert CRUD API is not implemented in this snapshot; proposed owner GSIs are not provisioned and AlertRulesRepository uses Scan.
- Reconcile AlertHistory contract fields with implementation. Current code uses attempts, lease, lock token, and last_error; proposed idempotency_key, notification_attempts, and TTL fields are absent. SNS Standard delivery does not promise exactly-once.
- Agree on freshness limits and stock market calendar behavior before deployment.

TV2's published AWS evidence is retained under docs/evidence/week3/. It was not independently queried during this integration run. No AWS resource was created or deployed.