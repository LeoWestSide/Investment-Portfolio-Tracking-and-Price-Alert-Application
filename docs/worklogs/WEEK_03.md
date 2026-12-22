# Week 3 worklog - TV1

Date: 2026-12-22. Branch: `feature/portfolio`.

## Completed

- Improved the AWS readiness script to check AWS CLI/SAM CLI, enforce
  `us-east-1`, validate STS identity, classify missing credentials and expired
  tokens without printing raw AWS errors, and perform a read-only consistent
  `GetItem` probe against the configured TV2 `LatestPrices` table when STS is
  available.
- Added portfolio API regressions for invalid request bodies, stale/missing
  prices, empty portfolios, and cross-user access to portfolio operations.
- Added Lambda regressions for missing, stale and future price records,
  scheduled snapshot skips, duplicate writes, invalid portfolio data, and
  sanitized request logging. Added direct tests for the cost-basis helper.
- Recorded current verification in `evidence/week-3/VERIFICATION.md` and AWS
  status in `evidence/week-3/AWS_READINESS.md`.

## Verification results

- Pytest: **149 passed** in 4.51 seconds.
- Branch-aware coverage: **82% total**; API **79%**; Lambda handlers **87%**;
  cost basis **100%**.
- PowerShell parser: pass.
- `sam validate --lint`: pass.
- `sam build`: pass; both Lambda artifacts built locally.
- AWS CLI and SAM CLI are installed. AWS credentials are not configured, so
  STS identity and the live TV2 `LatestPrices` `GetItem` remain unverified.
  The expired-token branch is implemented but was not exercisable in this
  environment.

No AWS resources were deployed or changed. No TV2 source code was changed and
`main` was not merged. Detailed results and limits are in the evidence files
linked above.
