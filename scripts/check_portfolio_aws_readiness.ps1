param(
  [ValidateSet("us-east-1")][string]$Region = "us-east-1",
  [string]$LabRoleArn,
  [string]$StackName,
  [string]$LatestPricesTableName = "LatestPrices"
)

$ErrorActionPreference = "Stop"
$blockers = [System.Collections.Generic.List[string]]::new()
$aws = Get-Command aws -ErrorAction SilentlyContinue
$sam = Get-Command sam -ErrorAction SilentlyContinue

function Invoke-CapturedCommand {
  param(
    [string]$CommandPath,
    [string[]]$Arguments
  )
  $previousErrorAction = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  try {
    $output = @(& $CommandPath @Arguments 2>&1)
    $exitCode = $LASTEXITCODE
    return [pscustomobject]@{
      ExitCode = $exitCode
      Text = ($output | ForEach-Object { "$_" }) -join [Environment]::NewLine
    }
  } finally {
    $ErrorActionPreference = $previousErrorAction
  }
}

if ($aws) {
  try {
    $versionResult = Invoke-CapturedCommand -CommandPath $aws.Source -Arguments @("--version")
    if ($versionResult.ExitCode -eq 0) {
      Write-Host "AWS CLI: available ($($versionResult.Text.Trim()))"
    } else {
      Write-Host "AWS CLI: unavailable (version check failed)"
      $blockers.Add("AWS CLI version check failed")
    }
  } catch {
    Write-Host "AWS CLI: unavailable (version check failed)"
    $blockers.Add("AWS CLI version check failed")
  }
} else {
  Write-Host "AWS CLI: unavailable (not installed or not on PATH)"
  $blockers.Add("install AWS CLI")
}

if ($sam) {
  try {
    $versionResult = Invoke-CapturedCommand -CommandPath $sam.Source -Arguments @("--version")
    if ($versionResult.ExitCode -eq 0) {
      Write-Host "SAM CLI: available ($($versionResult.Text.Trim()))"
    } else {
      Write-Host "SAM CLI: unavailable (version check failed)"
      $blockers.Add("SAM CLI version check failed")
    }
  } catch {
    Write-Host "SAM CLI: unavailable (version check failed)"
    $blockers.Add("SAM CLI version check failed")
  }
} else {
  Write-Host "SAM CLI: unavailable (not installed or not on PATH)"
  $blockers.Add("install AWS SAM CLI")
}

Write-Host "Target region: $Region"
$identity = $null
if ($aws) {
  # Keep the CLI response private: successful identity data and all raw errors
  # stay in memory and are never written to the console.
  $identityResult = Invoke-CapturedCommand -CommandPath $aws.Source -Arguments @(
    "sts", "get-caller-identity", "--region", $Region, "--output", "json"
  )
  $identityText = $identityResult.Text
  if ($identityResult.ExitCode -eq 0) {
    try {
      $identity = $identityText | ConvertFrom-Json -ErrorAction Stop
    } catch {
      $identity = $null
    }
  }

  if ($identity -and $identity.Account) {
    Write-Host "AWS credentials and STS identity: available (identity details suppressed)"
  } elseif ($identityText -match '(?i)ExpiredToken|ExpiredTokenException|security token.*expired') {
    Write-Host "AWS credentials: expired token"
    Write-Host "AWS STS identity: unavailable"
    $blockers.Add("renew the expired AWS session")
  } elseif ($identityText -match '(?i)Unable to locate credentials|NoCredentials|credentials could not be found|Unable to find credentials') {
    Write-Host "AWS credentials: not configured"
    Write-Host "AWS STS identity: unavailable"
    $blockers.Add("configure an active AWS session")
  } else {
    Write-Host "AWS credentials or STS identity: unavailable"
    $blockers.Add("verify AWS credentials and STS access")
  }
} else {
  Write-Host "AWS credentials and STS identity: not checked (AWS CLI unavailable)"
}

if ($identity -and $identity.Account) {
  $latestPricesResourceArn = $null
  $latestPricesTableArnMatch = [regex]::Match(
    $LatestPricesTableName,
    '^arn:[a-z0-9-]+:dynamodb:([^:]+):(\d{12}):table/([A-Za-z0-9_.-]{3,255})$'
  )
  if ($latestPricesTableArnMatch.Success) {
    if ($latestPricesTableArnMatch.Groups[1].Value -ne $Region) {
      Write-Host "TV2 LatestPrices GetItem: not checked (table ARN region differs from target region)"
      $blockers.Add("supply a LatestPrices ARN in the target region")
    } else {
      $latestPricesResourceArn = $LatestPricesTableName
      if ($latestPricesTableArnMatch.Groups[2].Value -eq $identity.Account) {
        Write-Host "TV2 LatestPrices table account scope: same-account"
      } else {
        Write-Host "TV2 LatestPrices table account scope: cross-account; read-only access will be checked"
      }
    }
  } elseif ($LatestPricesTableName -match '^[A-Za-z0-9_.-]{3,255}$') {
    $latestPricesResourceArn = "arn:aws:dynamodb:${Region}:$($identity.Account):table/${LatestPricesTableName}"
    Write-Host "TV2 LatestPrices table account scope: name-based reference (current account)"
  } else {
    Write-Host "TV2 LatestPrices GetItem: not checked (invalid table name or ARN)"
    $blockers.Add("supply a valid LatestPrices table name or DynamoDB table ARN")
  }

  if ($latestPricesResourceArn) {
    $probeKey = '{"asset_id":{"S":"stock:AWS-READINESS-PROBE"}}'
    $probeResult = Invoke-CapturedCommand -CommandPath $aws.Source -Arguments @(
      "dynamodb", "get-item", "--region", $Region, "--table-name", $LatestPricesTableName,
      "--key", $probeKey, "--consistent-read", "--output", "json"
    )
    $probeText = $probeResult.Text
    if ($probeResult.ExitCode -eq 0) {
      Write-Host "TV2 LatestPrices GetItem: available (read-only probe; response suppressed)"
    } elseif ($probeText -match '(?i)ExpiredToken|ExpiredTokenException|security token.*expired') {
      Write-Host "TV2 LatestPrices GetItem: blocked (AWS session expired)"
      $blockers.Add("renew the expired AWS session before checking LatestPrices")
    } elseif ($probeText -match '(?i)Unable to locate credentials|NoCredentials|credentials could not be found|Unable to find credentials') {
      Write-Host "TV2 LatestPrices GetItem: blocked (AWS credentials unavailable)"
      $blockers.Add("configure AWS credentials before checking LatestPrices")
    } elseif ($probeText -match '(?i)AccessDenied|not authorized|UnauthorizedOperation') {
      Write-Host "TV2 LatestPrices GetItem: denied (dynamodb:GetItem is not authorized)"
      Write-Host "Check the caller's GetItem policy and the existing TV2 table resource policy; no IAM policy was changed."
      $blockers.Add("grant the approved read-only GetItem access to the existing LatestPrices table")
    } elseif ($probeText -match '(?i)ResourceNotFoundException|Cannot do operations on a non-existent table') {
      Write-Host "TV2 LatestPrices GetItem: table not found in the selected region"
      $blockers.Add("confirm the existing TV2 LatestPrices table name and region")
    } else {
      Write-Host "TV2 LatestPrices GetItem: unavailable (details suppressed)"
      $blockers.Add("verify read-only GetItem access to the existing LatestPrices table")
    }
  }
} else {
  Write-Host "TV2 LatestPrices GetItem: not checked (STS identity unavailable)"
}

if (($LabRoleArn -or $StackName) -and -not ($LabRoleArn -and $StackName)) {
  $blockers.Add("supply LabRoleArn and StackName together for policy simulation")
}
if ($LabRoleArn -and $StackName) {
  if ($LabRoleArn -notmatch '^arn:aws:iam::\d{12}:role/.+') {
    throw "LabRoleArn must identify an existing role ARN. This script never creates roles."
  }
  if ($StackName -notmatch '^[A-Za-z][A-Za-z0-9-]{0,127}$') {
    throw "StackName is not a valid CloudFormation stack name."
  }

  if ($identity -and $identity.Account) {
    $account = $identity.Account
    $portfolioTable = "arn:aws:dynamodb:${Region}:${account}:table/${StackName}-Portfolios"
    $transactionTable = "arn:aws:dynamodb:${Region}:${account}:table/${StackName}-Transactions"
    $snapshotTable = "arn:aws:dynamodb:${Region}:${account}:table/${StackName}-PortfolioSnapshots"
    $latestPricesTable = if ($latestPricesResourceArn) {
      $latestPricesResourceArn
    } else {
      "arn:aws:dynamodb:${Region}:${account}:table/${LatestPricesTableName}"
    }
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
      $simulationResult = Invoke-CapturedCommand -CommandPath $aws.Source -Arguments @(
        "iam", "simulate-principal-policy", "--region", $Region,
        "--policy-source-arn", $LabRoleArn, "--action-names", $group.Actions,
        "--resource-arns", $group.Resources, "--output", "json"
      )
      if ($simulationResult.ExitCode -ne 0) {
        $blockers.Add("IAM policy simulation was unavailable; no AWS changes were attempted")
        break
      }
      $evaluation = $simulationResult.Text | ConvertFrom-Json
      foreach ($entry in $evaluation.EvaluationResults) {
        [pscustomobject]@{
          action = $entry.EvalActionName
          resource = ($entry.EvalResourceName -replace ":\d{12}:", ":<account>:")
          decision = $entry.EvalDecision
        }
      }
    }
    if ($rows) {
      $rows | Format-Table -AutoSize
      $denied = @($rows | Where-Object decision -ne "allowed")
      if ($denied.Count -gt 0) {
        $blockers.Add("IAM policy simulation found $($denied.Count) non-allowed action/resource result(s)")
      } else {
        Write-Host "IAM role simulation: all checked action/resource pairs allowed; permission boundaries still apply"
      }
    }
  } else {
    Write-Host "IAM role simulation: not checked (STS identity unavailable)"
  }
} else {
  Write-Host "IAM role simulation: not requested"
}

if ($blockers.Count -gt 0) {
  throw "Readiness blocked: $($blockers -join '; '). No AWS resources were changed."
}

Write-Host "AWS deployment readiness checks passed. No AWS resources were changed."
