param(
  [ValidateRange(1, 500)][int]$RequestCount = 20,
  [string]$OutputPath = "evidence/week-3/api-latency.csv"
)
$ErrorActionPreference = "Stop"
$baseUrl = $env:PORTFOLIO_API_URL
$token = $env:PORTFOLIO_API_TOKEN
if (-not $baseUrl -or -not $token) { throw "Set PORTFOLIO_API_URL and PORTFOLIO_API_TOKEN. The token is never printed." }
$headers = @{ Authorization = "Bearer $token" }
$rows = for ($i = 1; $i -le $RequestCount; $i++) {
  $watch = [System.Diagnostics.Stopwatch]::StartNew()
  try {
    Invoke-RestMethod -Method Get -Uri "$($baseUrl.TrimEnd('/'))/portfolios" -Headers $headers | Out-Null
    $watch.Stop()
    [pscustomobject]@{ sample = $i; latency_ms = [math]::Round($watch.Elapsed.TotalMilliseconds, 2); status = "success" }
  } catch {
    $watch.Stop()
    [pscustomobject]@{ sample = $i; latency_ms = [math]::Round($watch.Elapsed.TotalMilliseconds, 2); status = "error" }
  }
}
$directory = Split-Path -Parent $OutputPath
if ($directory) { New-Item -ItemType Directory -Force -Path $directory | Out-Null }
$rows | Export-Csv -NoTypeInformation -Path $OutputPath
$success = @($rows | Where-Object status -eq "success" | ForEach-Object { [double]$_.latency_ms } | Sort-Object)
if ($success.Count -eq 0) { throw "No successful API samples; inspect the endpoint and credentials." }
$p50 = $success[[math]::Floor(($success.Count - 1) * 0.50)]
$p95 = $success[[math]::Floor(($success.Count - 1) * 0.95)]
Write-Host "Client-observed GET latency: samples=$($rows.Count), success=$($success.Count), errors=$($rows.Count - $success.Count), p50=${p50}ms, p95=${p95}ms. CSV: $OutputPath"
Write-Host "These measurements include client/network latency and do not identify Lambda cold starts or compare Lambda memory configurations."
