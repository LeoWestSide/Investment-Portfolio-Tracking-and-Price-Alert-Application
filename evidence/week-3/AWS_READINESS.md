# AWS readiness and live LatestPrices status

Run date: 2026-12-22 (Asia/Bangkok). Target region: `us-east-1`.

TV2 supplied the `LatestPrices` table name/ARN and schema for this integration.
The ARN and account identifier are intentionally omitted from this public
evidence.

## Observed session status

- AWS CLI and AWS SAM CLI are installed.
- `aws sts get-caller-identity` returned no usable credentials. The status
  check suppressed all raw CLI errors and identity fields.
- Current-account comparison with TV2's table account could not be performed.
- No DynamoDB `GetItem` was attempted. Live reads and cross-account
  authorization are **unverified**.
- `scripts/smoke_test_latest_prices.py` was not run against AWS. It requires
  valid STS credentials and exits before any DynamoDB call when credentials are
  missing or expired.

The smoke test is covered by fake-session tests only. Contract integration
tests use local fixtures and a mock DynamoDB table, so they are not evidence of
AWS reachability or permission. No IAM policy or table resource policy was
changed, and no AWS resource was deployed or modified.

## Local verification

`sam validate --lint --template-file infrastructure/portfolio.yaml` passed.
`sam build --template-file infrastructure/portfolio.yaml` passed and built
both Lambda artifacts locally. The SAM parameter accepts an existing table
name or ARN; Lambda reads it from `LATEST_PRICES_TABLE` or
`LATEST_PRICES_TABLE_ARN`.
