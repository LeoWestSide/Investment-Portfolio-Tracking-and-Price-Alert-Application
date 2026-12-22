param(
  [Parameter(Mandatory = $true)][string]$StackName,
  [Parameter(Mandatory = $true)][ValidateSet("us-east-1", "us-west-2")][string]$Region,
  [Parameter(Mandatory = $true)][string[]]$ParameterOverrides,
  [switch]$ConfirmDeploy
)
$ErrorActionPreference = "Stop"
if (-not $ConfirmDeploy) {
  throw "No deployment performed. Re-run with -ConfirmDeploy after reviewing the SAM changeset and parameters."
}
$aws = Get-Command aws -ErrorAction SilentlyContinue
$sam = Get-Command sam -ErrorAction SilentlyContinue
if (-not $aws -or -not $sam) { throw "AWS CLI and SAM CLI are required." }
$identityJson = & $aws.Source sts get-caller-identity --region $Region --output json
if ($LASTEXITCODE -ne 0) { throw "AWS read-only caller identity check failed." }
$identity = $identityJson | ConvertFrom-Json
Write-Host "Authenticated AWS account $($identity.Account), principal $($identity.Arn)"
Write-Host "Reviewing changeset for stack $StackName in $Region. No direct resource creation occurs before changeset approval."
& $sam.Source deploy --template-file .aws-sam/build/template.yaml `
  --stack-name $StackName --region $Region --parameter-overrides @ParameterOverrides `
  --no-fail-on-empty-changeset --confirm-changeset
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
