param(
  [Parameter(Mandatory = $true)][string]$StackNamePrefix,
  [Parameter(Mandatory = $true)][uri]$ApiUrl128,
  [Parameter(Mandatory = $true)][uri]$ApiUrl256,
  [Parameter(Mandatory = $true)][uri]$ApiUrl512,
  [ValidateRange(1, 500)][int]$RequestCount = 20,
  [ValidateSet("us-east-1", "us-west-2")][string]$Region = "us-east-1",
  [string]$OutputPath = "evidence/week-3/lambda-memory-benchmark.csv",
  [switch]$IncludeCloudWatchInit
)
$ErrorActionPreference = "Stop"
$token = $env:PORTFOLIO_API_TOKEN
if (-not $token) { throw "Set PORTFOLIO_API_TOKEN in the process environment. The token is never printed." }
$aws = Get-Command aws -ErrorAction SilentlyContinue
if (-not $aws) { throw "AWS CLI is required to verify the deployed Lambda memory profiles." }

function Get-Quantile([double[]]$Values, [double]$Quantile) {
  if ($Values.Count -eq 0) { return $null }
  $sorted = @($Values | Sort-Object)
  $index = [math]::Ceiling($sorted.Count * $Quantile) - 1
  return [double]$sorted[[math]::Max(0, $index)]
}

$profiles = @(
  @{ Memory = 128; Url = $ApiUrl128 },
  @{ Memory = 256; Url = $ApiUrl256 },
  @{ Memory = 512; Url = $ApiUrl512 }
)
$results = foreach ($memoryProfile in $profiles) {
  $functionName = "$StackNamePrefix-$($memoryProfile.Memory)-PortfolioApiFunction"
  $previousErrorAction = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  $configuredMemory = & $aws.Source lambda get-function-configuration --region $Region `
    --function-name $functionName --query MemorySize --output text 2>$null
  $configurationExit = $LASTEXITCODE
  $ErrorActionPreference = $previousErrorAction
  if ($configurationExit -ne 0 -or [int]$configuredMemory -ne [int]$memoryProfile.Memory) {
    throw "Lambda configuration check failed for the $($memoryProfile.Memory) MB profile; no benchmark samples were accepted."
  }

  $latencies = [System.Collections.Generic.List[double]]::new()
  $errors = 0
  for ($sample = 0; $sample -lt $RequestCount; $sample++) {
    $watch = [System.Diagnostics.Stopwatch]::StartNew()
    try {
      Invoke-RestMethod -Method Get -Uri "$($memoryProfile.Url.AbsoluteUri.TrimEnd('/'))/portfolios" `
        -Headers @{ Authorization = "Bearer $token" } | Out-Null
      $watch.Stop()
      $latencies.Add([math]::Round($watch.Elapsed.TotalMilliseconds, 2))
    } catch {
      $watch.Stop()
      $errors++
    }
  }

  $initDurations = [System.Collections.Generic.List[double]]::new()
  if ($IncludeCloudWatchInit) {
    $logGroup = "/aws/lambda/$StackNamePrefix-$($memoryProfile.Memory)-PortfolioApiFunction"
    $startTime = [DateTimeOffset]::UtcNow.AddDays(-1).ToUnixTimeMilliseconds()
    $previousErrorAction = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $messages = & $aws.Source logs filter-log-events --region $Region --log-group-name $logGroup `
      --start-time $startTime --filter-pattern '"Init Duration:"' `
      --query 'events[*].message' --output text 2>$null
    $logsExit = $LASTEXITCODE
    $ErrorActionPreference = $previousErrorAction
    if ($logsExit -ne 0) { throw "CloudWatch read failed for the configured profile; no raw log was written." }
    foreach ($match in [regex]::Matches(($messages -join "`n"), 'Init Duration:\s*([0-9.]+)\s*ms')) {
      $initDurations.Add([double]$match.Groups[1].Value)
    }
  }

  [pscustomobject]@{
    memory_mb = $memoryProfile.Memory
    successful_requests = $latencies.Count
    failed_requests = $errors
    client_latency_p50_ms = Get-Quantile $latencies.ToArray() 0.50
    client_latency_p95_ms = Get-Quantile $latencies.ToArray() 0.95
    cold_start_samples_24h = $initDurations.Count
    init_duration_p50_ms = Get-Quantile $initDurations.ToArray() 0.50
    init_duration_p95_ms = Get-Quantile $initDurations.ToArray() 0.95
  }
}

$directory = Split-Path -Parent $OutputPath
if ($directory) { New-Item -ItemType Directory -Force -Path $directory | Out-Null }
$results | Export-Csv -NoTypeInformation -Path $OutputPath
Write-Host "Recorded client latency and optional CloudWatch init-duration summaries for 128/256/512 MB profiles."
Write-Host "Client timings include network/API Gateway latency. CloudWatch init samples are log-derived for the prior 24 hours, not correlated to individual requests. CSV: $OutputPath"
