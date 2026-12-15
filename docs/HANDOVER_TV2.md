# Week 2 handover for TV2: Alert Engine data contract

## Status

The shared specification is [DATA_CONTRACT.md](contracts/DATA_CONTRACT.md)
(v2.0 proposal). This is a documentation-only handover: no TV2 business logic,
AWS resource, table, index, or API was implemented or deployed. `backend/alerts/`
and `backend/market_data/` remain placeholders. Existing TV1 Portfolio data and
the LatestPrices fixture contract are preserved.

## Implementation boundary

TV2 owns Market Data collection/normalization and LatestPrices writes, alert
API/evaluation, AlertRules, AlertHistory, scheduling, SNS/notification
delivery, retries, DLQ, and monitoring. TV1 owns Portfolio and its financial
semantics, ledger, portfolio authorization source, and the Portfolio
integration/read adapter contract. Alert evaluation must read Portfolio and
LatestPrices only; it must never mutate those TV1/market quote records.

Current local portfolio integration exposes `get_portfolio(portfolio_id)`;
`PortfolioAccount.owner_id` can be absent for legacy/local records. For a
portfolio-scoped alert, fail closed if the record/owner is missing or owner
does not match the rule principal. Cross-service IAM/API wiring is not present.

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

The handover was prepared against `backend/portfolio/`,
`backend/market_data/`, `backend/alerts/`, `tests/test_data_contract.py`,
`tests/fixtures/latest_prices.json`, `docs/contracts/API_CONTRACT.md`,
`README.md`, and the week-1 reports/evidence. The full 97-test suite passed
after the documentation update. Command and result are recorded in
`evidence/week-2/VERIFICATION.md`.
