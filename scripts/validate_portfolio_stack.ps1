param(
  [string]$Template = "infrastructure/portfolio.yaml"
)
$ErrorActionPreference = "Stop"
$sam = Get-Command sam -ErrorAction SilentlyContinue
if (-not $sam) { throw "AWS SAM CLI is not installed; template validation was not run." }
& $sam.Source validate --lint --template-file $Template
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
