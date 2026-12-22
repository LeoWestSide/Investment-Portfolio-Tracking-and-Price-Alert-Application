# Week 3 verification — TV2 LatestPrices integration

Run date: 2026-12-22 (Asia/Bangkok). Branch: `feature/portfolio`.
Starting commit: `5d082be`.

## Checks

| Check | Result |
|---|---|
| Full pytest with branch coverage | PASS: 165 passed in 4.68s |
| Total branch-aware coverage | 82% (`backend.portfolio`) |
| API coverage | 81% |
| LatestPrices adapter coverage | 85% |
| Service coverage | 88% |
| Lambda handler coverage | 87% |
| `sam validate --lint --template-file infrastructure/portfolio.yaml` | PASS |
| `sam build --template-file infrastructure/portfolio.yaml` | PASS: both Lambda artifacts built locally |
| PowerShell parser and readiness check | PASS for parser; AWS readiness blocked because credentials are unavailable |
| Mock contract integration | PASS: four asset fixtures through API valuation and scheduled snapshot |

The contract tests use local schema fixtures and a fake DynamoDB table. They
verify exact-key strongly consistent `GetItem`, `Decimal` prices, freshness
from `fetched_at`, invalid/missing data, AccessDenied and
ResourceNotFoundException handling, realized/unrealized P&L, ROI, API quote
times and snapshot totals. They do not contact AWS.

## AWS boundary

The STS identity check returned no usable credentials. Account comparison and
live DynamoDB reads therefore did not run. The read-only smoke test is
implemented and fake-session tested; it was not run against AWS. No account
ID, credentials or raw AWS errors are recorded. No IAM/resource policy was
changed, no AWS resources were deployed, no TV2 source was changed, and `main`
was not merged.

SAM build required package-index access for the pinned backend dependency; the
successful build wrote only local `.aws-sam` artifacts.
