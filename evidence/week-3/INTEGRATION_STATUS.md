# TV1/TV2 integration status

Updated: 2026-12-22. Integration branch: integration/week-3.

## Merged source

This branch starts at origin/main 50a7efb209ae7d12076988c4a8a79c875a0c7d47 and includes:

- TV1 origin/feature/portfolio at 8547fcd37f9dd803978f168eedcf15a5d964a912, merged by a1829693c6980f0fbfa6c5b77840d38ec5da981f.
- TV2 origin/feature/market-alert at ce3f88c76d00a24a757ded87bee2dd677ceb8947, merged by 77dd0c55a03c5c7eb654cad74d68e598171c4a50.

Conflicts in README.md, docs/contracts/API_CONTRACT.md, docs/contracts/DATA_CONTRACT.md, and docs/worklogs/WEEK_03.md were manually reconciled. Both histories remain intact.

## LatestPrices contract

TV2 supplied a table keyed by asset_id (String), with no sort key. Required item fields are asset_id, asset_type, currency, price (DynamoDB Number), source, symbol, timestamp, and fetched_at. Fixture assets are crypto:BTC, crypto:ETH, stock:AAPL, and stock:TSLA. The account-specific ARN is not repeated in this public document.

TV1's Portfolio adapter reads by exact asset_id with GetItem and ConsistentRead=True. It retains Decimal, validates USD, symbol/type/key consistency, positive finite prices and UTC timestamps, and applies configured age checks to fetched_at. Missing or invalid records fail closed, never as zero.

The TV2 alert repository uses exact-key GetItem, validates the returned schema and key identity, and preserves price as Decimal. Its current GetItem does not set ConsistentRead. Alert evaluation checks fetched_at record age and timestamp market-data age. The shared thresholds and stock market calendar need a jointly agreed deployment policy.

The table name/ARN is supplied through LATEST_PRICES_TABLE or LATEST_PRICES_TABLE_ARN. No AWS account ID is hardcoded into the adapter or SAM template.

## Integrated and tested paths

- Mock contract tests cover all four TV2 asset fixtures through the Portfolio adapter, dashboard valuation, and snapshot path.
- System tests exercise collector output into LatestPrices and downstream Portfolio and alert behavior with in-memory DynamoDB, S3, and SNS fakes.
- Missing, stale, malformed, wrong-currency, mismatched-key and AWS service-error cases fail closed. Dashboard P&L includes realized/unrealized results and unrealized ROI; snapshots consume the same Portfolio price adapter.
- Portfolio read ownership checks deny cross-user reads. The TV2 AlertEvaluationService does not yet call the TV1 PortfolioReadAdapter, so portfolio-scoped alert authorization is not integrated.

Latest results: full suite 483 passed, 1 skipped; branch-aware backend coverage 82%. Integration folder: 11 passed, 1 skipped. The skipped test is opt-in live AWS access. See VERIFICATION.md and SYSTEM_INTEGRATION.md.

## AWS boundary

The readiness run found no usable credentials. STS identity, account comparison, live LatestPrices GetItem and cross-account permission remain unverified. The test results above are mock-backed and no AWS resources or policies were changed.

TV2-published deployment screenshots are retained under docs/evidence/week3/. They were not independently queried during this integration run.