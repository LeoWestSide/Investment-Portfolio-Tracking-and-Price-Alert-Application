param(
  [string]$Template = "infrastructure/portfolio.yaml",
  [switch]$UseContainer = $true
)
$ErrorActionPreference = "Stop"
$sam = Get-Command sam -ErrorAction SilentlyContinue
if (-not $sam) { throw "AWS SAM CLI is not installed; build was not run." }
$samArgs = @("build", "--template-file", $Template)
if ($UseContainer) { $samArgs += "--use-container" }
& $sam.Source @samArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
