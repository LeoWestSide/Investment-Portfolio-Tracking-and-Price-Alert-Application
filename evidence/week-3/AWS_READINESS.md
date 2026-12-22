# AWS deployment readiness

Run date: 2026-12-22 (Asia/Bangkok). Command:
`./scripts/check_portfolio_aws_readiness.ps1 -Region us-east-1`.

## Observed results

- AWS CLI 2.44.3 and AWS SAM CLI 1.175.0 are installed and on `PATH`.
- The requested target region was `us-east-1`.
- The AWS CLI returned the no-credentials condition. The script reported
  `AWS credentials: not configured`; it suppressed the raw CLI response and
  caller identity fields.
- STS caller identity was unavailable, so the script did not call DynamoDB.
- Read access to TV2's existing `LatestPrices` table is **not verified**.
  The read-only, strongly consistent `GetItem` probe only runs after STS
  succeeds. Supply the actual table name with `-LatestPricesTableName` if it
  differs from the default `LatestPrices`.
- IAM policy simulation was not requested. No AWS resources were changed.

The script recognizes missing credentials and expired-token responses and
prints sanitized status only. The missing-credentials path was observed today;
the expired-token path needs an expired session to exercise. Credentials,
account ID, identity JSON and raw AWS errors are not included in console output
or this evidence.

## Local deployment preparation

`sam validate --lint --template-file infrastructure/portfolio.yaml` passed.
`sam build --template-file infrastructure/portfolio.yaml` passed after package
index access allowed SAM to resolve the pinned backend requirements. Both are
local checks. No deploy, changeset, Lambda invocation, or live TV2 table read
was performed.
