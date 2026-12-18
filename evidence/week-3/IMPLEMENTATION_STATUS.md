# TV1 week 2/week 3 implementation status

This is a source-level status against the execution brief. “Implemented” below
means code or documentation exists locally; only the Python unit tests listed
in `VERIFICATION.md` were executed. No AWS resource or frontend build was
verified.

| Work item | Local status | Evidence | Remaining acceptance work |
|---|---|---|---|
| M1.1 portfolio schema/ownership and deployment definition | Partial | `docs/contracts/PORTFOLIO_DYNAMODB.md`, `infrastructure/portfolio.yaml` | SAM validate/build, deployment review, real table migration/permissions |
| M1.2 CRUD, ledger, WAC/P&L, atomic writes/OCC | Partial | `backend/portfolio/accounts.py`, `service.py`; tests in `tests/portfolio/` | DynamoDB Local/AWS transaction and contention tests; error/retry semantics review |
| M1.3 authenticated API Lambda | Partial | `backend/portfolio/api.py`, `lambda_handlers.py`, `docs/contracts/PORTFOLIO_API.md` | Deploy and verify Cognito/API Gateway routes, CORS, authorizer claims, logs |
| M1.4 read-only LatestPrices adapter | Partial | `backend/portfolio/latest_prices.py`; `test_latest_prices.py` | Verify against deployed TV2 table/IAM, agreed currency and freshness parameters |
| M1.5 snapshots/scheduler | Partial | `backend/portfolio/snapshots.py`, `lambda_handlers.py`, SAM schedule | SAM validation and deployed schedule, retries, pagination, snapshot idempotency checks |
| M1.6 portfolio UI | Partial | `frontend/portfolio/` | Install dependencies, build, browser/accessibility/API integration verification |
| M1.7 AWS IaC/readiness scripts | Partial | `infrastructure/portfolio.yaml`, `scripts/*portfolio*.ps1` | SAM/CloudFormation validation, LabRole permission check, approved deploy and smoke test |
| TV2 read-only Portfolio adapter | Partial | `backend/portfolio/read_adapter.py`, `docs/HANDOVER_TV2.md`, unit tests | Integrate branch, grant scoped `GetItem`, test against TV1-owned table |
| AlertRules/AlertHistory and Alert Engine | Not implemented by TV1 | Proposal in `docs/contracts/DATA_CONTRACT.md` | TV2 must confirm unresolved choices and implement its owned functionality |

## Integration decisions and blockers

- Existing TV1 portfolio tables stay TV1-owned. The SAM template creates only
  the TV1 portfolio tables. It does not create or mutate TV2's LatestPrices.
- `LatestPrices` reads use the exact canonical `asset_id` key, request a
  strongly consistent read, validate fields/currency/timestamps, and reject
  missing/stale/future data. Freshness ages are required deployment inputs.
- The read adapter denies missing portfolios, absent/wrong owners, and absent
  holdings. It is a Python library component, not a deployed cross-service
  endpoint; IAM and cross-service runtime access remain unfinished.
- The local `origin/main` snapshot has market data and LatestPrices code but
  no Alert Engine implementation. The later TV2 hash cited in the user's
  brief is absent from local Git objects and could not be fetched here.
- The Alert contract remains proposed. GSI names/projections, false-to-true
  durable cursor, cooldown defaults, retention/TTL, market freshness policy,
  retry/DLQ policy, reset API, and adapter/IAM integration need agreement.

No cloud acceptance item is marked complete. The local Python suite passes,
but it uses in-memory/fake clients for the new integration paths.
