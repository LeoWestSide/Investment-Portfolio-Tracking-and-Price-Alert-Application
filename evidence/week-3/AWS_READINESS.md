# AWS readiness and live LatestPrices status

Run date: 2026-12-22. Target region: us-east-1.

TV2 supplied the LatestPrices schema and table reference for AWS Academy Learner Lab. Public evidence intentionally omits the ARN and AWS account identifier.

## Observed session status

- AWS CLI 2.44.3 and AWS SAM CLI 1.175.0 are installed.
- The readiness script reports no usable AWS credentials. STS caller identity is unavailable.
- The current AWS account could not be compared with TV2's account.
- No live DynamoDB GetItem was attempted; live table reachability and cross-account authorization are unverified.
- The opt-in smoke test was not run against AWS. It checks STS before any DynamoDB call.
- No IAM policy or table resource policy was changed. No AWS resource was deployed or modified.

The local integration tests and smoke-test unit tests use fake clients. They do not prove AWS reachability.

## Local deployment checks

sam validate --lint --template-file infrastructure/portfolio.yaml passed.
sam build --template-file infrastructure/portfolio.yaml passed and built the TV1 Portfolio API and snapshot Lambda artifacts locally. The table reference is configured through LATEST_PRICES_TABLE or LATEST_PRICES_TABLE_ARN; it is not hardcoded in source. Package downloads required network access. No deployment command was run.