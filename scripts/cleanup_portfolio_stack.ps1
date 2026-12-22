param(
  [Parameter(Mandatory = $true)][string]$StackName,
  [Parameter(Mandatory = $true)][ValidateSet("us-east-1", "us-west-2")][string]$Region,
  [switch]$ConfirmDelete
)
$ErrorActionPreference = "Stop"
if (-not $ConfirmDelete) {
  throw "No cleanup performed. Re-run with -ConfirmDelete after confirming the stack name and retained data policy."
}
$sam = Get-Command sam -ErrorAction SilentlyContinue
if (-not $sam) { throw "AWS SAM CLI is not installed; cleanup was not run." }
Write-Warning "The stack contains DynamoDB tables with Retain policies; deleting the stack keeps portfolio data and log groups."
& $sam.Source delete --stack-name $StackName --region $Region --no-prompts
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
