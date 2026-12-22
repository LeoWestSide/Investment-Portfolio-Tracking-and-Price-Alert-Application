# Portfolio API handler test results

The API tests use API Gateway-shaped events and an in-memory portfolio service.
They verify local handler behavior and do not represent HTTP, Cognito, or
deployed API Gateway integration tests.

Coverage includes authenticated portfolio operations; rejecting client-supplied
owners; denying another user on portfolio rename, delete, transactions, P&L,
performance and trade creation; invalid JSON/body fields; transaction
idempotency, duplicates and oversells; and P&L behavior for empty portfolios,
missing price service and stale prices. Unexpected service errors are returned
without exposing their detail.

Current full suite: **165 passed**. `backend.portfolio.api` coverage is **81%**
with branch coverage enabled. The TV2 LatestPrices contract integration test
drives all four asset fixtures through the dashboard valuation route and
scheduled snapshot path using a fake DynamoDB table. Live AWS, Cognito and HTTP
behavior remain unverified. See `PYTEST_RESULTS.txt` and `COVERAGE_REPORT.txt`
for the full run summary.
