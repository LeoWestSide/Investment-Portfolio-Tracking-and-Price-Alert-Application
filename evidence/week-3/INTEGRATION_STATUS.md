# TV1/TV2 integration status

## 2026-12-22 LatestPrices integration update

TV2 supplied the live table contract for AWS Academy Learner Lab in
`us-east-1`: table `LatestPrices`, partition key `asset_id` (String), and no
sort key. Items contain `asset_id`, `asset_type`, `currency`, numeric `price`,
`source`, `symbol`, `timestamp`, and `fetched_at`. The supplied asset set is
`crypto:BTC`, `crypto:ETH`, `stock:AAPL`, and `stock:TSLA`. The table ARN and
account identifier are intentionally not repeated in this public handover.

TV1's adapter now reads each exact `asset_id` with a strongly consistent,
read-only `GetItem`. DynamoDB Number values remain `Decimal`; missing items
raise a missing-price error and never become zero. Currency, canonical asset
identity, UTC timestamps, future timestamps, and positive finite prices are
validated. Freshness is based on `fetched_at`. `timestamp` is still checked
for valid UTC form and future values, but its age does not replace the
`fetched_at` freshness check. AccessDenied and ResourceNotFound are surfaced as
sanitized dependency failures; the scheduled snapshot Lambda propagates those
failures so its configured retry can run.

Lambda configuration accepts either `LATEST_PRICES_TABLE` or
`LATEST_PRICES_TABLE_ARN`; the SAM parameter `LatestPricesTableName` accepts a
table name or ARN and passes it through without embedding an account ID.
Dashboard P&L responses now include unrealized ROI over open cost basis and
the per-asset `fetched_at` values. Snapshots use the same adapter and reject
missing or ineligible prices.

`tests/integration/test_tv2_latest_prices_contract.py` exercises all four
schema fixtures through the adapter, dashboard API and scheduled snapshot
path. It uses a fake DynamoDB table and is mock-backed contract integration,
not an AWS integration result. `scripts/smoke_test_latest_prices.py` is the
separate live smoke command; it calls STS first and skips all DynamoDB reads if
credentials or identity are unavailable. The current environment returned no
usable STS credentials, so live reads and cross-account authorization remain
unverified. A future cross-account AccessDenied result must be resolved through
the approved caller `dynamodb:GetItem` permission and the existing TV2 table
resource policy; this work makes no IAM or resource-policy changes.

Refs inspected after `git fetch --all --prune`:

- TV1 `origin/feature/portfolio`: `5d082be` at the start of this integration.
- TV2 `origin/main`: `50a7efb`.
- TV2 `origin/feature/market-alert`: `69480a7`.
- `origin/develop`: `0fd6dd1`, the shared foundation; no TV1 Portfolio code.

`main` has only `backend/portfolio/__init__.py` and `tests/portfolio/.gitkeep`.
The full TV1 Portfolio service/tests are on `feature/portfolio`, not merged to
main. `feature/market-alert` contains the later evaluator/scheduler/notification
code and its own contract-status notes. A fetch is complete; no branch was
checked out or merged in this workspace.

A merge trial of fetched `origin/main` and `origin/feature/portfolio`
completed without textual conflicts in an isolated temporary clone and was
aborted before commit. This checks mergeability only, not integrated runtime
behavior. The trial did not change either real branch.

## Compatibility

- TV2 LatestPrices uses `asset_id` as the exact key, USD quote currency, and
  crypto provider symbols such as `BTCUSDT` while canonical identity remains
  `crypto:BTC`. TV1's read adapter validates that pairing, does a strongly
  consistent exact-key read, and enforces the configured age limit. Unit tests
  use a fake DynamoDB table, not TV2's live table.
- TV1's read-only Portfolio adapter returns owner-checked portfolio currency
  and open assets; missing portfolio, owner mismatch/absence, or missing
  holding fail closed. It is a Python library, not a network endpoint.
- TV2 must receive only `GetItem` on the TV1 Portfolio table for this adapter.
  No live IAM permission or cross-service execution test exists.
- `condition_met` is present in TV2's current alert contract as the
  false-to-true edge cursor. However the proposed AlertRules owner GSI is not
  provisioned; the market-alert repository uses `Scan`. Its status notes say
  alert CRUD API and live AlertRules/AlertHistory persistence are incomplete.
- TV2 evaluation source creates a UUID `event_id`; a stable
  `idempotency_key` required by the shared contract is not present in the
  inspected trigger event. Confirm deduplication before retry/concurrency is
  treated as exactly-once at the engine boundary.
- TV1 adds `backend/requirements.txt` with pinned Lambda runtime packages;
  TV2 has a root `requirements.txt` with unpinned shared/dev dependencies and
  no `backend/requirements.txt`. The merge trial found no textual conflict,
  but the combined dependency policy should be agreed and lockfiles
  regenerated in CI.
- TV2 currently has only `infrastructure/.gitkeep`, so no competing SAM
  template was found. This avoids a file-level infrastructure conflict, but
  stack names and LabRole permission scope still need coordinated review.
- Cooldown defaults, TTL/retention, freshness calendar/limits, GSI names,
  retry/DLQ choices, re-arm semantics, and Portfolio IAM remain decisions for
  both members. Do not infer agreement from the proposal document.

TV2 can continue asset-scoped engine development from
`feature/market-alert@69480a7`. Portfolio-scoped alerts need TV1 code from
`feature/portfolio`, agreed permissions, and cross-service tests. No TV2 source
was edited in this work.
