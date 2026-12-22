# TV1 week 2/week 3 implementation status

This is a source-level status against the execution brief. “Implemented” below
means code or documentation exists locally; Python tests and a frontend build
were run as recorded in `VERIFICATION.md`. No AWS resources were deployed.

| Work item | Local status | Evidence | Remaining acceptance work |
|---|---|---|---|
| M1.1 portfolio schema/ownership and deployment definition | Implemented locally; CloudFormation not deployed | `docs/contracts/PORTFOLIO_DYNAMODB.md`, `infrastructure/portfolio.yaml`; SAM lint/build pass | Confirm LabRole policy, table naming/migration, deploy and inspect resources |
| M1.2 CRUD, ledger, WAC/P&L, atomic writes/OCC | Implemented and locally tested | `backend/portfolio/accounts.py`, `service.py`; 120 tests pass | AWS/DynamoDB transaction and contention tests; coverage gaps include account repository paths |
| M1.3 authenticated API Lambda | Implemented and handler-tested | `backend/portfolio/api.py`, `lambda_handlers.py`; cross-user route test | Deploy and verify Cognito/API Gateway, CORS, authorizer, and logs end-to-end |
| M1.4 read-only LatestPrices adapter | Implemented and fake-tested | `backend/portfolio/latest_prices.py`, `test_latest_prices.py` | Verify table name/schema/IAM and freshness policy with live TV2 data |
| M1.5 snapshots/scheduler | Implemented locally; schedule not deployed | `backend/portfolio/snapshots.py`, `lambda_handlers.py`; SAM lint/build pass | Verify schedule/retry behavior and snapshot idempotency on AWS |
| M1.6 portfolio UI | Implemented; production build passes | `frontend/portfolio/`; `npm ci` and `npm run build` pass | Browser, accessibility and deployed API integration verification |
| M1.7 AWS IaC/readiness scripts | SAM template validates/builds; AWS readiness blocked | `infrastructure/portfolio.yaml`, `scripts/*portfolio*.ps1` | Inspect actual LabRole boundary, AWS credentials, deploy approval and smoke test |
| TV2 read-only Portfolio adapter | Partial | `backend/portfolio/read_adapter.py`, `docs/HANDOVER_TV2.md`, unit tests | Integrate branch, grant scoped `GetItem`, test against TV1-owned table |
| AlertRules/AlertHistory and Alert Engine | Not implemented by TV1 | Proposal in `docs/contracts/DATA_CONTRACT.md` | TV2 must confirm unresolved choices and implement its owned functionality |

## Latest fetched TV2 branch review

| Ref | Commit | Pytest | Source-level status |
|---|---|---:|---|
| `origin/main` | `50a7efb209ae7d12076988c4a8a79c875a0c7d47` | 251 passed, 1 AWS test skipped | Transactional single-rule evaluator and state/repository tests exist; no Portfolio adapter/API integration |
| `origin/feature/market-alert` | `69480a76007e2e310cf0b69b28d7fbfb32936472` | 314 passed, 1 AWS test skipped | Adds batch/scheduled evaluator and notification retry worker; TV2 contract status says alert CRUD API and live alert-table verification remain unfinished |

Both suites were run from temporary exports of the fetched commits. Their one
skip is `tests/integration/test_latest_prices_aws.py` because AWS integration
is disabled. The latest market-alert docs record that collector pipeline
resources were deployed in Learner Lab, but this audit could not independently
query AWS. See `VERIFICATION.md` for tool limits and exact test evidence.

At fetch time `origin/main` did not contain the TV1 Portfolio implementation:
its `backend/portfolio/` tree contained only `__init__.py`, and
`tests/portfolio/` contained only `.gitkeep`. TV1's portfolio commits through
`c653840` were pushed on `feature/portfolio` but are not
ancestors of `origin/main`. The fetched refs had diverged from the common
foundation by 10 commits on `main` and 12 on `feature/portfolio`. The source
diff includes 95 changed/added files (9,948 insertions, 109 deletions), so
integration requires an explicit review/merge; none was performed.

## Integration decisions and blockers

- Existing TV1 portfolio tables stay TV1-owned. The SAM template creates only
  the TV1 portfolio tables. It does not create or mutate TV2's LatestPrices.
- `LatestPrices` reads use the exact canonical `asset_id` key, request a
  strongly consistent read, validate fields/currency/timestamps, and reject
  missing/stale/future data. Freshness ages are required deployment inputs.
- The read adapter denies missing portfolios, absent/wrong owners, and absent
  holdings. It is a Python library component, not a deployed cross-service
  endpoint; IAM and cross-service runtime access remain unfinished.
- Fetch after the TV1 push confirmed `origin/main` at
  `50a7efb209ae7d12076988c4a8a79c875a0c7d47` and
  `origin/feature/market-alert` at
  `69480a76007e2e310cf0b69b28d7fbfb32936472`. Main now contains a
  transactional evaluator and alert repositories/state machine with tests;
  the market-alert branch adds a scheduled evaluator. The branch contract
  reports the Alert API and live AlertRules/AlertHistory integration as
  unfinished, its repository still uses `scan()` rather than the proposed
  owner GSI, and portfolio ownership/holding checks are blocked on the TV1
  adapter.
- The branch contract adds `condition_met` as the false-to-true cursor. GSI
  names/projections, cooldown defaults, retention/TTL, market freshness
  policy, retry/DLQ policy, reset API, and adapter/IAM integration still need
  agreement. Main's event creation uses a generated `event_id`; its history
  schema/API should be checked for the stable `idempotency_key` required by
  the shared contract before relying on cross-invocation deduplication.

No cloud acceptance item is marked complete. The local Python suite passes,
but it uses in-memory/fake clients for the new integration paths.
