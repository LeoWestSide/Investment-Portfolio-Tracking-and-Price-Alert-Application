# Week 3 verification

Run date: 2026-12-22 (Asia/Bangkok). Branch: `feature/portfolio`.
Starting feature commit: `63c9f04` (`fix(portfolio): default SAM build to local mode`).

## Checks run today

| Check | Result |
|---|---|
| `git status --short --branch` and branch check | PASS: `feature/portfolio`; before edits HEAD matched `origin/feature/portfolio` at `63c9f04` |
| `git fetch origin` | PASS: remote refs fetched; no merge performed |
| `python -m pytest -q --cov=backend.portfolio --cov-branch --cov-report=term-missing` | PASS: 149 passed in 4.51s; total branch-aware coverage 82% |
| `backend.portfolio.api` coverage | 79% |
| `backend.portfolio.lambda_handlers` coverage | 87% |
| `backend.portfolio.cost_basis` coverage | 100% |
| PowerShell parser for `scripts/check_portfolio_aws_readiness.ps1` | PASS |
| `sam validate --lint --template-file infrastructure/portfolio.yaml` | PASS: valid SAM template |
| `sam build --template-file infrastructure/portfolio.yaml` | PASS: both Lambda artifacts built locally |
| AWS readiness script in `us-east-1` | BLOCKED as expected: AWS CLI and SAM CLI found; credentials not configured; STS unavailable; LatestPrices read skipped |

The pytest run covers absent and stale price behavior, malformed and invalid
transaction requests, duplicate and oversell conflicts, and cross-user denial
on portfolio routes. New Lambda tests exercise scheduled snapshots with missing,
stale and future quotes, invalid portfolio data, idempotent writes, and storage
errors. The `cost_basis.py` branches now have direct tests.

Tool versions reported locally: Python 3.12.10, AWS CLI 2.44.3, and AWS SAM
CLI 1.175.0. SAM validation/build used telemetry disabled and an APPDATA
directory under TEMP. SAM's first build attempt could not resolve the pinned
`boto3==1.44.22` package in the restricted network; retrying with approved
package-index access succeeded. This only produced local `.aws-sam` artifacts.

The readiness script reported `AWS credentials: not configured`. It did not
call DynamoDB because STS identity was unavailable. The `ExpiredToken` path is
implemented but could not be exercised without an expired AWS session. No AWS
resources were created, changed, deployed, or deleted. The optional IAM policy
simulation was not requested. No AWS-backed LatestPrices result is claimed.

No TV2 source files were changed and `main` was not merged.
