param(
  [switch]$RunMutationChecks
)
$ErrorActionPreference = "Stop"
$baseUrl = $env:PORTFOLIO_API_URL
$token = $env:PORTFOLIO_API_TOKEN
if (-not $baseUrl -or -not $token) {
  throw "Set PORTFOLIO_API_URL and PORTFOLIO_API_TOKEN in the process environment. The token is never printed."
}
$headers = @{ Authorization = "Bearer $token" }
$result = Invoke-RestMethod -Method Get -Uri "$($baseUrl.TrimEnd('/'))/portfolios" -Headers $headers
Write-Host "Authenticated GET /portfolios succeeded; returned $(@($result).Count) item(s)."
if (-not $RunMutationChecks) { return }
$id = "smoke-$([guid]::NewGuid().ToString('N'))"
$body = @{ portfolio_id = $id; name = "API smoke check"; currency = "USD" } | ConvertTo-Json
$created = $false
try {
  Invoke-RestMethod -Method Post -Uri "$($baseUrl.TrimEnd('/'))/portfolios" -Headers $headers -ContentType "application/json" -Body $body | Out-Null
  $created = $true
  Invoke-RestMethod -Method Patch -Uri "$($baseUrl.TrimEnd('/'))/portfolios/$id" -Headers $headers -ContentType "application/json" -Body (@{ name = "API smoke check renamed" } | ConvertTo-Json) | Out-Null
  Write-Host "Portfolio create/rename checks succeeded."
} finally {
  if ($created) {
    Invoke-WebRequest -Method Delete -Uri "$($baseUrl.TrimEnd('/'))/portfolios/$id" -Headers $headers | Out-Null
    Write-Host "Deleted the empty smoke-check portfolio."
  }
}
