# Week 2 handover for TV2: Alert Engine data contract

## Status

The shared specification is [DATA_CONTRACT.md](contracts/DATA_CONTRACT.md)
(v2.0 proposal). This is a documentation-only Alert Engine handover: no TV2
alert business logic, alert resource, index, or API was implemented here.
`backend/alerts/` and `backend/market_data/` remain placeholders. Existing TV1
Portfolio data and the LatestPrices fixture contract are preserved.

## Week 3 LatestPrices integration note

TV2 has now supplied the current LatestPrices table details: AWS Academy
Learner Lab, `us-east-1`, table `LatestPrices`, partition key `asset_id`
(String), no sort key, and the existing fields `asset_id`, `asset_type`,
`currency`, `price` (DynamoDB Number), `source`, `symbol`, `timestamp`, and
`fetched_at`. The supplied canonical assets are `crypto:BTC`, `crypto:ETH`,
`stock:AAPL`, and `stock:TSLA`. The table ARN/account identifier is kept out
of this document.

TV1 consumes this contract with exact-key, strongly consistent `GetItem`
calls only. The adapter uses `Decimal`, treats missing items as unavailable,
checks `fetched_at` for freshness, and validates currency, canonical
`asset_id`, timestamp format/future values, and positive price. It does not
write to LatestPrices. The table reference is provided at runtime using
`LATEST_PRICES_TABLE` or `LATEST_PRICES_TABLE_ARN`; the SAM parameter accepts
either a table name or ARN.

Portfolio API P&L now includes unrealized ROI on open cost basis and per-asset
fetch times. Scheduled snapshots use the same read adapter. Contract tests
cover all four supplied assets with local fixtures. These are mock-backed
tests, not a live TV2 integration. The read-only smoke script checks STS first
and makes no DynamoDB call without a valid session. STS credentials were
unavailable in the current workspace, so cross-account access and actual table
permissions remain for a credentialed smoke run. No TV2 IAM or table policy
was changed.

## Implementation boundary

TV2 owns Market Data collection/normalization and LatestPrices writes, alert
API/evaluation, AlertRules, AlertHistory, scheduling, SNS/notification
delivery, retries, DLQ, and monitoring. TV1 owns Portfolio and its financial
semantics, ledger, portfolio authorization source, and the Portfolio
integration/read adapter contract. Alert evaluation must read Portfolio and
LatestPrices only; it must never mutate those TV1/market quote records.

TV1 now provides a read-only source adapter in
`backend/portfolio/read_adapter.py`. Construct
`PortfolioReadAdapter(repository)` using the TV1 DynamoDB account repository,
then call:

```python
view = adapter.get_portfolio(owner_id=rule.owner_id,
                             portfolio_id=rule.portfolio_id)
holding = adapter.get_holding(owner_id=rule.owner_id,
                             portfolio_id=rule.portfolio_id,
                             asset_id=rule.asset_id)
```

The portfolio view returns only `portfolio_id`, currency, and open asset IDs.
The holding view returns quantity and currency; average cost and remaining
basis are omitted unless a trusted caller explicitly requests
`include_cost_basis=True`. Missing portfolio, missing/incorrect owner, or
missing open holding all raise the same `PortfolioReadDenied` exception.
Legacy records without `owner_id` therefore fail closed.

This is a Python integration component, not a deployed cross-service endpoint.
TV2 must bring the adapter and matching TV1 repository code into its build
after branch integration. A separate TV2 execution role should receive only
`dynamodb:GetItem` on the TV1 Portfolios table (no Query/Scan/Put/Update/Delete)
and use an authenticated rule's persisted `owner_id`; this remains a table
read permission and relies on the adapter's owner check. Do not deploy or add
an HTTP route to TV2's source tree as part of TV1 changes. No AWS IAM wiring or
live cross-service test has been performed.

## Key proposed decisions

- AlertRules base key: `alert_id`; AlertHistory base key:
  (`alert_id`, `event_id`). Proposed owner/portfolio and owner/history GSIs
  are described in the contract but need TV2 confirmation and infrastructure.
- Canonical assets use `stock:AAPL` / `crypto:BTC`. Keep `asset_symbol`
  uppercase and validate it against persisted `asset_id` and `asset_type`.
- Compare positive finite Decimal prices/thresholds in the same currency.
  Threshold operators are `GT`, `GTE`, `LT`, `LTE`.
- Proposed alert types are `ONE_TIME` and `REPEATING`. Trigger on a durable
  false-to-true edge. A one-time alert becomes `TRIGGERED` and disabled.
  Repeating alerts require a new false-to-true edge and cooldown; no periodic
  reminders while the condition remains true.
- History records an idempotency identity and notification delivery state.
  Use conditional writes/version checks and bounded retries. SNS Standard
  delivery is not exactly-once.
- Missing, stale, future-dated, malformed, or currency-mismatched prices are
  ineligible; never substitute zero. Freshness limits remain configurable.

## Confirm with TV1/TV2 before locking implementation

GSI names/projections and deployment, persistent condition-edge cursor
(`condition_met` or equivalent), holding requirement for portfolio alerts,
cooldown default, history TTL/retention, market freshness/calendar values,
SNS retry/backoff/DLQ settings, one-time re-arm API, and read adapter/IAM for
TV2's read-only Portfolio access. The contract marks these as unresolved. Do
not expand the Portfolio or LatestPrices schemas to solve alert needs.

## Review and verification

The TV1 adapter and contract tests are on `feature/portfolio` at
`18751ea357a588be684fcc1b47f84c15b4c2d680`. After the push, a remote fetch
confirmed `origin/main` at `50a7efb209ae7d12076988c4a8a79c875a0c7d47` and
`origin/feature/market-alert` at `69480a76007e2e310cf0b69b28d7fbfb32936472`.
The main commit contains a transactional alert evaluation service and
unit-tested alert repositories/state machine. The market-alert branch adds
the scheduled evaluator and a contract status section. Neither branch has
implemented portfolio ownership/open-holding integration; the market-alert
contract explicitly records that as blocked on the TV1 adapter. The adapter
tests here use local fakes and are not AWS cross-service tests.

Source review of the fetched versions also found integration gaps to resolve
before calling the shared alert contract fully implemented: the
`feature/market-alert` rule and history list methods use `scan()` and the
proposed owner GSIs are not provisioned; the branch contract says there is no
alert CRUD API; evaluation fetches a quote but has no Portfolio adapter call;
generated `event_id` is used for history, while a stable cross-invocation
`idempotency_key` is not visible in the evaluated event schema. TV2 docs
record deployed collector resources, but alert table integration is not
verified against live DynamoDB. Treat alert evaluation/notification code as
implemented and locally unit-tested, with these API, indexed access,
idempotency, and portfolio integration items still open.

For portfolio-aware engine integration, TV2 should use
`feature/portfolio@18751ea` (or the TV1 adapter files and matching TV1
repository code from that commit). TV2 can continue asset-scoped rule
evaluation on its own branch. Portfolio-scoped evaluation still requires
integration, scoped IAM `GetItem` permission, and a runtime test against the
TV1-owned table. Do not assume merge into main has occurred: at fetch time,
`feature/portfolio` and `main` had diverged.

## Compatibility check against the available TV2 `main` snapshot

The source visible at the last local `origin/main` ref has
`backend/storage/latest_prices_repo.py`, `backend/market_data/normalizer.py`,
and `backend/market_data/freshness_validator.py`. Its writer validates the
shared required LatestPrices fields, persists `price` as `Decimal`, and
requires `currency == USD`. The crypto normalizer preserves provider pair
symbols such as `BTCUSDT` while using canonical `asset_id` such as
`crypto:BTC`. TV1's reader therefore accepts the normalized provider suffixes
used by that TV2 source, still reads by canonical partition key, requires USD,
and independently checks UTC/future/stale timestamp constraints. Do not
replace the shared `symbol` field with a client-provided alias or identify an
asset by symbol alone.

That snapshot's LatestPrices `get_price` does a base-table GetItem but does
not request strong consistency; TV1's reader requests `ConsistentRead=True`.
TV2's freshness helper currently has 300-second crypto and 900-second stock
constants and a market-open switch, while the shared contract leaves the
deployment thresholds/calendar unresolved. The TV1 SAM template makes stock
and crypto ages required deployment parameters with no defaults; agree the
values with TV2 before deployment.

The most recent fetch inspected `origin/main` at
`50a7efb209ae7d12076988c4a8a79c875a0c7d47` and
`origin/feature/market-alert` at
`69480a76007e2e310cf0b69b28d7fbfb32936472`. The former contains a
transactional evaluator; the latter contains the scheduled evaluator and
current TV2 contract-status notes. Those notes identify the Portfolio adapter,
Alert CRUD API, owner-index GSIs, and live alert-table integration as
unfinished. See `evidence/week-3/INTEGRATION_STATUS.md` for details and
remaining choices.
