# TV1 AWS deployment guide (Learner Lab)

This is deployment preparation only. No AWS resource was created or queried by
this work. The template creates new, stack-scoped TV1 tables and an authenticated
API; it does not adopt existing tables or touch TV2 resources.

## Prerequisites

- AWS CLI and AWS SAM CLI installed on Windows (this workspace used current-user
  AWS CLI and temporary Node/SAM tool environments).
- Docker Desktop only if invoking
  `scripts/build_portfolio_stack.ps1 -UseContainer`. The default is the local
  builder; this workspace lacks Docker.
- An active Learner Lab session, existing LabRole ARN and existing Cognito user
  pool ARN. No IAM user/role or identity pool is created by this stack.
- The readiness check targets `us-east-1`; confirm the deployment region with
  the group before preparing a stack.
- Agree the EventBridge snapshot cadence and stock/crypto freshness limits.
- Pick a stack name unique to the group's account and an exact HTTPS dashboard
  origin. Do not pass API keys or AWS credentials as template parameters.

## Validate and build

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m compileall -q backend tests scripts
.\.venv\Scripts\python.exe -m pip check
.\scripts\check_portfolio_aws_readiness.ps1 -Region us-east-1
.\scripts\validate_portfolio_stack.ps1
.\scripts\build_portfolio_stack.ps1
```

The readiness script checks STS and makes a read-only, strongly consistent
`GetItem` probe against the existing TV2 `LatestPrices` table (default name
`LatestPrices`; `-LatestPricesTableName` accepts a table name or ARN). It
suppresses caller identity, response data and raw AWS errors. Optional IAM policy
simulation runs when `LabRoleArn` and `StackName` are supplied; it requires
`iam:SimulatePrincipalPolicy`. A denied or unavailable simulation blocks the
readiness result; it is not treated as permission to deploy.

After obtaining an active Learner Lab session and agreeing the stock/crypto
freshness limits, the optional live smoke test reads the four shared asset keys
only. It checks STS first and exits without a DynamoDB call if credentials are
missing or expired:

```powershell
$env:AWS_REGION = "us-east-1"
$env:LATEST_PRICES_TABLE_ARN = "<existing TV2 table ARN>"
$env:STOCK_MAX_AGE_SECONDS = "<agreed stock age>"
$env:CRYPTO_MAX_AGE_SECONDS = "<agreed crypto age>"
.\.venv\Scripts\python.exe scripts/smoke_test_latest_prices.py
```

The table reference can also be supplied through `LATEST_PRICES_TABLE`. The
smoke test does not print account IDs, prices or raw AWS errors, and never
writes to LatestPrices.

On 2026-12-18, `sam validate --lint` and
`scripts/build_portfolio_stack.ps1` in local mode passed. The local
builder emitted Linux `.so` dependencies for the Lambda artifact, but no
container invoke or Lambda runtime execution was tested. Do not treat this as
an AWS deployment check.

## Deploy review

Before deployment, verify the IAM role has only the documented actions, the
parameter values are agreed, and the changeset names only the stack-scoped TV1
tables, API, Lambdas, log groups, and schedule. The schedule is disabled by
default and has no default cadence. Enable it only after quote freshness and
cadence are agreed. Never deploy with a wildcard CORS origin.
Point-in-time recovery is configurable and disabled by default to control
Learner Lab spend; agree backups and retention before enabling it.

```powershell
$parameters = @(
  "Environment=dev",
  "LabRoleArn=arn:aws:iam::<account>:role/LabRole",
  "CognitoUserPoolArn=arn:aws:cognito-idp:us-east-1:<account>:userpool/<pool-id>",
  "ApiAllowedOrigin=https://<approved-dashboard-host>",
  "LatestPricesTableName=<existing-tv2-table>",
  "SnapshotScheduleExpression=rate(1 day)",
  "StockMaxAgeSeconds=<agreed-seconds>",
  "CryptoMaxAgeSeconds=<agreed-seconds>",
  "EnablePointInTimeRecovery=DISABLED",
  "EnableSnapshotSchedule=DISABLED"
)
.\scripts\deploy_portfolio_stack.ps1 -StackName investment-portfolio-dev `
  -Region us-east-1 -ParameterOverrides $parameters -ConfirmDeploy
```

The example schedule value is illustrative only; it is not an approved cadence.
The script checks caller identity without printing credential material, then
uses SAM's changeset confirmation. Review the changeset in the terminal before
accepting it. The user must explicitly run the script.

## Post-deploy smoke test and rollback

Set `PORTFOLIO_API_URL` and `PORTFOLIO_API_TOKEN` in the current PowerShell
process (do not put them in files or command history). Then run the read-only
test first:

```powershell
.\scripts\test_portfolio_api.ps1
```

Only run `-RunMutationChecks` in an isolated test stage; the script creates,
renames and deletes one empty portfolio. A non-empty portfolio is deliberately
not auto-deleted. Keep the CloudFormation stack and DynamoDB backups until the
integration is accepted. Roll back application code by deploying the previous
template/package; do not delete tables to roll back. The template sets
`DeletionPolicy: Retain` on all TV1 tables and log groups. Stack cleanup is an
explicit separate action and preserves those data resources.

## Snapshot and monitoring behavior

EventBridge invokes the snapshot function with the stable scheduled event time.
The schedule target retries failed invocations at most twice within one hour.
Each portfolio is isolated: empty portfolios, missing/ineligible prices and
currency errors are counted as skips; duplicate `(portfolio_id,timestamp)`
writes are counted as already existing. The function scans portfolio items in
pages, so runtime will grow with account size. Monitor invocation duration and
timeouts before increasing the schedule scope. Snapshot values include only
holdings market value (no cash-flow-adjusted performance).

Lambda logs use JSON records with request ID, root operation, duration, status
and error category. They omit principal IDs, portfolio IDs, prices, quantities,
tokens and exception details. The API authorizer requires the supplied existing
Cognito user pool. CloudWatch LogGroup resources use the configured retention.

## Existing LabRole permissions

The template attaches the existing LabRole to both Lambda functions; it does
not create IAM resources or inline policies. Before deployment, verify that
the existing role allows only the actions below on the stack's exact table,
GSI, and log-group ARNs. Both functions share this role and receive the
combined permission set. Separate function roles require separately approved
existing execution roles.

- TV1 Portfolios: `GetItem`, `PutItem`, `UpdateItem`, `DeleteItem`, `Query`,
  `Scan` (only for the scheduled all-portfolio snapshot job), and
  `TransactWriteItems` (the atomic trade transaction touches this table).
- TV1 Transactions: `GetItem`, `PutItem`, `Query`, `TransactWriteItems`.
- TV1 PortfolioSnapshots: `PutItem`, `Query`.
- Existing TV2 LatestPrices: `GetItem` only.
- The two named Lambda log groups: `CreateLogStream`, `PutLogEvents`.

The role must not get write permissions on LatestPrices, AlertRules or
AlertHistory. Check the actual Learner Lab permission boundary before deploy;
do not add IAM roles/users to work around a denied action.

## Optional memory-profile benchmark

After separately approved deployments with memory sizes 128, 256 and 512 MB,
provide the three API URLs to `scripts/benchmark_portfolio_memory.ps1`. It
first verifies each named Lambda function's configured memory using the
operator's read-only `lambda:GetFunctionConfiguration` permission, then records
client-observed p50/p95 latency and request failures. Add
`-IncludeCloudWatchInit` to read `Init Duration` samples from the three
functions' CloudWatch log groups for the previous 24 hours; that read needs
`logs:FilterLogEvents`. Init samples are summarized independently and are not
correlated with individual HTTP requests. The script does not deploy stacks
or change Lambda memory settings.
