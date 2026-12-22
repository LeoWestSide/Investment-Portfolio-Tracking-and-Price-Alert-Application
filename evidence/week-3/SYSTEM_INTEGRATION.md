# Week 3 system integration

Date: 2026-12-22. Branch: integration/week-3.

## Source refs and merge history

The branch was created from origin/main at 50a7efb209ae7d12076988c4a8a79c875a0c7d47. It preserves both feature histories with non-fast-forward merge commits:

- TV1 origin/feature/portfolio: 8547fcd37f9dd803978f168eedcf15a5d964a912, merged by a1829693c6980f0fbfa6c5b77840d38ec5da981f.
- TV2 origin/feature/market-alert: ce3f88c76d00a24a757ded87bee2dd677ceb8947, merged by 77dd0c55a03c5c7eb654cad74d68e598171c4a50.

Manual conflict resolution combined README.md, docs/contracts/API_CONTRACT.md, docs/contracts/DATA_CONTRACT.md, and docs/worklogs/WEEK_03.md. No merge was squashed and no history was rewritten.

At the initial fetch, main and TV1 shared foundation 0fd6dd1. The comparison showed 10 main-only commits and 16 TV1-only commits from that base. The TV2 market-alert branch was based on current main and added 16 commits. No source branch was reset or rebased.

## Integrated behavior

- The LatestPrices contract uses the asset_id partition key and the supplied required attributes. Four schema fixtures cover crypto:BTC, crypto:ETH, stock:AAPL, and stock:TSLA.
- The TV1 Portfolio price provider performs read-only exact-key DynamoDB GetItem calls with ConsistentRead enabled, retains DynamoDB Number values as Decimal, validates canonical identity, USD currency, positive finite price, UTC timestamp and fetched_at, and uses fetched_at for configured freshness. Missing or invalid prices are rejected rather than converted to zero.
- The TV2 alert repository reads by exact asset_id and now validates all required fields, Decimal-compatible price, currency, timestamps, and the returned asset identity. Alert evaluation checks both fetched_at record age and timestamp market-data age.
- Dashboard valuation, realized and unrealized P&L, unrealized ROI, and portfolio snapshots use the TV1 price provider. Cross-system fixtures exercise a multi-asset portfolio. For the test trade, 10 AAPL at USD 100 valued at USD 120 gives USD 200 unrealized profit and 20% ROI; a sale of 2 at USD 110 gives USD 20 realized profit, USD 160 remaining unrealized profit, and USD 180 total P&L.
- Alert regression tests cover stale fetched_at and sanitized dependency errors. One-time triggers disable the rule after transition to TRIGGERED.
- Owner-scoped Portfolio read adapter rejects another user's access. Portfolio-scoped rule evaluation is not connected to that adapter.

## Test evidence

Full pytest run (UTC): 2026-12-22 12:01:05Zâ€“12:01:24Z. Integration run (UTC): 12:01:24Zâ€“12:01:25Z.

The integration folder ran 11 passed and 1 skipped. The skip is tests/integration/test_latest_prices_aws.py, which requires RUN_AWS_INTEGRATION_TESTS=1. This run had no usable AWS credentials, so no live DynamoDB operation was made. The test workflows use actual collector, repository, Portfolio API/valuation/snapshot, alert evaluation/state machine, and notification-worker modules; DynamoDB, S3, and SNS boundaries are in-memory fakes.

The full branch-aware suite passed 483 tests with 1 skip and 82% total backend coverage. Module results include Portfolio API 82%, Lambda handlers 87%, cost_basis 100%, LatestPrices Portfolio adapter 85%, shared LatestPrices repository 89%, alert engine 91%, and alert evaluation service 86%.

Python compileall, pip check, SAM lint/build, frontend npm ci/build, and git diff check passed. The SAM template builds the TV1 Portfolio functions only. No deployment, CloudFormation change, IAM edit, or live TV2 read was performed.

## AWS status and remaining decisions

AWS CLI and SAM CLI are installed. The readiness script found no usable credentials, so STS identity, account comparison, live GetItem and cross-account permissions remain unverified. No credentials or account identifier are recorded here.

See KNOWN_LIMITATIONS.md for the TV2 Alert API, owner-index, Portfolio alert authorization, AlertHistory schema, and live-service boundaries.