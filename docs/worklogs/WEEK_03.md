# Week 3 worklog — system integration

Date: 2026-12-22. Integration branch: `integration/week-3`.

## TV1 — Portfolio

- Aligned the LatestPrices reader with TV2's table schema and four canonical
  asset keys. It uses exact, strongly consistent, read-only `GetItem` calls,
  preserves DynamoDB prices as `Decimal`, and validates price, currency,
  identity, and UTC timestamps.
- Portfolio valuation checks quote `fetched_at` freshness and reports
  per-asset fetch times. The dashboard P&L response includes realized and
  unrealized P&L and unrealized ROI. Scheduled snapshots use the same adapter.
- Added configuration by table name or ARN, sanitized AWS read failures, and a
  read-only smoke command that checks STS before attempting DynamoDB reads.
- TV1 verification on its feature branch: 165 tests passed, branch-aware
  coverage 82%, SAM lint/build passed. The system integration results below
  supersede these branch-only numbers for the combined repository.

## TV2 — Market Data and Alerts

TV2's published Week 3 evidence records the following AWS work. These claims
refer to TV2's evidence artifacts; this integration run did not deploy or
independently re-run those AWS resources.

- AlertEvaluator package synchronized and deployed as `TV2-AlertEvaluator`;
  the recorded runtime is Python 3.13, handler
  `backend.alerts.alert_evaluator_lambda.lambda_handler`, role `LabRole`, and
  environment tables `AlertRules`, `LatestPrices`, and `AlertHistory`.
- The recorded test invocation returned HTTP 200. Its evaluation count was
  zero because the sample alert had already reached `TRIGGERED`.
- `TV2-NotificationWorker` is recorded with an active EventBridge schedule
  `rate(1 minute)` and the configured `InvestmentPortfolioAlerts` SNS topic.
- The recorded alert-to-email run changed an `AlertHistory` event from
  `PENDING` to `SENT`; the worker reported one sent message and a subsequent
  invocation had no pending event. Further concurrency stress is not claimed.
- TV2's complete test command reported 307 passed. Its CloudWatch dashboard and
  deployment screenshots remain under [`docs/evidence/week3/`](../evidence/week3/).

## Shared integration boundary

- `LatestPrices` has partition key `asset_id` (String), no sort key, and the
  contract fields `asset_type`, `currency`, `price` (Number), `source`,
  `symbol`, `timestamp`, and `fetched_at`. Canonical assets are `crypto:BTC`,
  `crypto:ETH`, `stock:AAPL`, and `stock:TSLA`.
- TV1's Portfolio adapter uses `fetched_at` for storage freshness. TV2's Alert
  Engine uses the market observation `timestamp` for alert eligibility. Both
  timestamps are UTC; tests and evidence record these distinct meanings.
- AlertRules persists `condition_met` to detect false-to-true edges. The
  portfolio read adapter exists in TV1, but TV2's evaluator is not connected to
  it; portfolio-scoped alert authorization and AWS permissions remain open.
- TV2's `AlertRulesRepository` still lists active rules with `Scan`, and no
  alert management API is implemented in this repository snapshot.
- AWS account comparison and live LatestPrices access were not possible in the
  TV1 workspace because usable STS credentials were unavailable. No IAM or
  resource policy was changed during integration.

## Combined verification

The combined suite and integration-specific counts, coverage, compiler,
dependency, SAM, frontend, and diff-check results are recorded in
[`evidence/week-3/README.md`](../../evidence/week-3/README.md),
[`SYSTEM_INTEGRATION.md`](../../evidence/week-3/SYSTEM_INTEGRATION.md), and
[`INTEGRATION_TEST_RESULTS.txt`](../../evidence/week-3/INTEGRATION_TEST_RESULTS.txt).
