param(
  [ValidateSet("us-east-1", "us-west-2")][string]$Region = "us-east-1",
  [string]$LabRoleArn,
  [string]$StackName,
  [string]$LatestPricesTableName
)
$ErrorActionPreference = "Stop"
$aws = Get-Command aws -ErrorAction SilentlyContinue
$sam = Get-Command sam -ErrorAction SilentlyContinue
if (-not $aws) { throw "AWS CLI is not installed or not on PATH." }
if (-not $sam) { throw "AWS SAM CLI is not installed or not on PATH." }

# Capture the identity only to establish that the session works; never print it.
$previousErrorAction = $ErrorActionPreference
$ErrorActionPreference = "Continue"
$identityText = & $aws.Source sts get-caller-identity --region $Region --output json 2>$null
$identityExit = $LASTEXITCODE
$ErrorActionPreference = $previousErrorAction
if ($identityExit -ne 0) { throw "No usable AWS session for the selected region; no AWS changes were attempted." }
$identity = $identityText | ConvertFrom-Json
if (-not $identity.Account) { throw "AWS caller identity response was incomplete." }
Write-Host "AWS CLI session: available (identity details suppressed)"
Write-Host "Target region: $Region"
Write-Host "SAM CLI: $(& $sam.Source --version)"

if (-not $LabRoleArn -and -not $StackName -and -not $LatestPricesTableName) {
  Write-Host "LabRole policy simulation: not requested; verify the permission boundary before deployment."
  return
}
if (-not $LabRoleArn -or -not $StackName -or -not $LatestPricesTableName) {
  throw "Supply LabRoleArn, StackName, and LatestPricesTableName together to run policy simulation."
}
if ($LabRoleArn -notmatch '^arn:aws:iam::\d{12}:role/.+') {
  throw "LabRoleArn must identify an existing role ARN. This script never creates roles."
}
if ($StackName -notmatch '^[A-Za-z][A-Za-z0-9-]{0,127}$') { throw "StackName is not a valid CloudFormation stack name." }
if ($LatestPricesTableName -notmatch '^[A-Za-z0-9_.-]{3,255}$') { throw "LatestPricesTableName is invalid." }

$account = $identity.Account
$portfolioTable = "arn:aws:dynamodb:${Region}:${account}:table/${StackName}-Portfolios"
$transactionTable = "arn:aws:dynamodb:${Region}:${account}:table/${StackName}-Transactions"
$snapshotTable = "arn:aws:dynamodb:${Region}:${account}:table/${StackName}-PortfolioSnapshots"
$latestPricesTable = "arn:aws:dynamodb:${Region}:${account}:table/${LatestPricesTableName}"
$apiLog = "arn:aws:logs:${Region}:${account}:log-group:/aws/lambda/${StackName}-PortfolioApiFunction:*"
$snapshotLog = "arn:aws:logs:${Region}:${account}:log-group:/aws/lambda/${StackName}-PortfolioSnapshotFunction:*"
$groups = @(
  @{ Actions = @("dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem", "dynamodb:DeleteItem", "dynamodb:Scan", "dynamodb:TransactWriteItems"); Resources = @($portfolioTable) },
  @{ Actions = @("dynamodb:Query"); Resources = @($portfolioTable, "$portfolioTable/index/OwnerPortfoliosIndex") },
  @{ Actions = @("dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:Query", "dynamodb:TransactWriteItems"); Resources = @($transactionTable) },
  @{ Actions = @("dynamodb:PutItem", "dynamodb:Query"); Resources = @($snapshotTable) },
  @{ Actions = @("dynamodb:GetItem"); Resources = @($latestPricesTable) },
  @{ Actions = @("logs:CreateLogStream", "logs:PutLogEvents"); Resources = @($apiLog, $snapshotLog) }
)
$rows = foreach ($group in $groups) {
  $previousErrorAction = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  $result = & $aws.Source iam simulate-principal-policy --region $Region `
    --policy-source-arn $LabRoleArn --action-names $group.Actions `
    --resource-arns $group.Resources --output json 2>$null
  $simulationExit = $LASTEXITCODE
  $ErrorActionPreference = $previousErrorAction
  if ($simulationExit -ne 0) {
    throw "IAM policy simulation was unavailable or denied. Check the existing LabRole and permission boundary in AWS; no changes were attempted."
  }
  $evaluation = $result | ConvertFrom-Json
  foreach ($entry in $evaluation.EvaluationResults) {
    [pscustomobject]@{
      action = $entry.EvalActionName
      resource = ($entry.EvalResourceName -replace ":\d{12}:", ":<account>:")
      decision = $entry.EvalDecision
    }
  }
}
$rows | Format-Table -AutoSize
$denied = @($rows | Where-Object decision -ne "allowed")
if ($denied.Count -gt 0) {
  throw "The role simulation found $($denied.Count) non-allowed action/resource result(s). No deployment was attempted."
}
Write-Host "All simulated action/resource pairs were allowed. Review SCPs, permission boundaries, and the Learner Lab policy before deployment."
