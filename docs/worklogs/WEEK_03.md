# Week 3 worklog - TV1

Date: 2026-12-22. Branch: `feature/portfolio`.

## Completed

- Aligned the TV1 LatestPrices reader with TV2's supplied table schema and
  four canonical asset keys. It performs exact, consistent, read-only GetItem
  calls, keeps DynamoDB numbers as `Decimal`, and enforces freshness using
  `fetched_at`.
- Added safe handling for missing items, invalid identity/currency/timestamps,
  AccessDenied and missing-table responses. Snapshot Lambda retries dependency
  failures instead of recording them as valid or silently skipping them.
- Added table name/ARN environment configuration, cross-account scope checks,
  and a read-only AWS smoke script that exits before DynamoDB access unless STS
  identity succeeds.
- Exposed unrealized ROI and per-asset fetch timestamps in valuation/API
  responses, and tested the four-asset contract through the dashboard P&L API
  and scheduled snapshot with mock DynamoDB fixtures.
- Updated `evidence/week-3/INTEGRATION_STATUS.md`,
  `evidence/week-3/VERIFICATION.md`, `evidence/week-3/AWS_READINESS.md`, and
  `docs/HANDOVER_TV2.md` with mock-vs-AWS boundaries and remaining permissions.

## Verification results

- Pytest: **165 passed** in 4.68 seconds.
- Branch-aware coverage: **82% total**; API **81%**; LatestPrices adapter
  **85%**; service **88%**; Lambda handlers **87%**.
- PowerShell parser: pass.
- `sam validate --lint`: pass.
- `sam build`: pass; both Lambda artifacts built locally.
- STS returned no usable credentials. Account comparison, live table reads,
  and cross-account authorization remain unverified; no AWS resource or policy
  was changed.

No AWS resources were deployed or changed. No TV2 source code was changed and
`main` was not merged. Detailed results and limits are in the evidence files
linked above.
