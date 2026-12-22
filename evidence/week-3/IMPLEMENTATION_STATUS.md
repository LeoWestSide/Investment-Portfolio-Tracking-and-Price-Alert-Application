# Week 3 integrated implementation status

Updated: 2026-12-22. Branch: integration/week-3.

| Area | Integrated status | Evidence | Remaining work |
|---|---|---|---|
| TV1 Portfolio service, API, ledger, valuation and snapshots | Merged and locally tested | backend/portfolio; 483-test combined run | Verify deployed Cognito/API Gateway and DynamoDB behavior |
| TV1 LatestPrices adapter | Merged; exact-key read, Decimal, schema/currency/identity/freshness checks | backend/portfolio/latest_prices.py; contract and system tests | Live STS and table permission check |
| TV2 market data, alert evaluator, state and notification worker | Merged and locally regression-tested | backend/collector, backend/market_data, backend/alerts; tests/alerts | Live table, schedule, SNS and CloudWatch behavior remain unverified in this run |
| Cross-system workflows | Mock-backed tests cover collection, Portfolio valuation/snapshots, alert evaluation and notification flow | tests/integration/test_system_integration.py | Run with approved AWS credentials and deployed service boundaries |
| Portfolio ownership adapter | Owner-denial behavior tested | backend/portfolio/read_adapter.py | Wire it into TV2 evaluation for portfolio-scoped alerts |
| Alert management API and owner GSIs | Not implemented/provisioned in this snapshot; repository uses Scan | docs/contracts/DATA_CONTRACT.md | TV2 API and indexed access implementation |
| AWS deployment | No deployment performed | AWS_READINESS.md | Credentials, account/permission review, and separate deployment approval |
| Frontend | npm ci and TypeScript/Vite production build pass | FRONTEND_BUILD.txt | Browser, accessibility, and deployed API validation |

## Current checks

Full pytest: 483 passed, 1 skipped, 0 failed. Branch-aware backend coverage: 82%. The skipped test is the opt-in live AWS test because credentials were unavailable. Python compileall, pip check, SAM lint/build, frontend build, and diff check pass. See VERIFICATION.md and BUILD_RESULTS.txt.

The merge commits preserve both TV1 and TV2 histories. They are not evidence that the integration branch has been merged into main or deployed.