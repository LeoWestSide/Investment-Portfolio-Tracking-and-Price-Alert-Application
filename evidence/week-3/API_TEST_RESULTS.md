# Portfolio API handler test results

These tests use API Gateway-shaped events and an in-memory Portfolio service. They verify local handler behavior; they are not HTTP, Cognito, or deployed API Gateway tests.

Coverage includes authenticated operations, rejecting client-supplied owners, cross-user denials, malformed input, idempotency and invalid trades, plus missing and stale price handling. Unexpected service details are not returned to clients.

The historical standalone TV1 verification reported 165 passed and 81% branch-aware coverage for backend.portfolio.api. That branch-only count is superseded by the combined integration run: 483 passed, 1 skipped, and 82% total backend branch-aware coverage. Current API module coverage is 82%. See PYTEST_RESULTS.txt and COVERAGE_REPORT.txt for the latest combined run.