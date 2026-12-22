# Week 3 system verification

Date: 2026-12-22. Branch: integration/week-3.

## Automated checks

| Check | Result |
|---|---|
| Full pytest with branch coverage | PASS: 483 passed, 1 skipped, 0 failed |
| Total backend branch-aware coverage | 82% |
| System/integration folder | PASS: 11 passed, 1 skipped |
| python -m compileall -q backend tests scripts | PASS |
| python -m pip check | PASS: no broken requirements |
| SAM validate --lint | PASS |
| SAM build | PASS: TV1 Portfolio API and snapshot artifacts |
| Frontend npm ci and npm run build | PASS |
| git diff --check | PASS |

The only skipped test is the opt-in live LatestPrices AWS test. It was not enabled because the session had no usable STS credentials. Integration coverage uses local DynamoDB, S3, and SNS fakes with actual application modules; it is not live AWS evidence.

## Mock-backed behavior covered

Four LatestPrices schema fixtures cover crypto:BTC, crypto:ETH, stock:AAPL, and stock:TSLA. Tests exercise exact-key reads, Decimal prices, missing and stale data, invalid currency/timestamps/asset identity, AWS AccessDenied and ResourceNotFound errors, multi-asset valuation, snapshots, P&L/ROI, one-time alert state, notification behavior, and cross-user Portfolio access denial.

## AWS status

AWS CLI and SAM CLI are installed. STS identity, account comparison, live GetItem, and cross-account access remain unverified because credentials were unavailable. No credentials or account identifiers are recorded. No IAM or resource policy was changed and no AWS resource was deployed.

Detailed command outputs are in PYTEST_RESULTS.txt, COVERAGE_REPORT.txt, INTEGRATION_TEST_RESULTS.txt, and BUILD_RESULTS.txt.