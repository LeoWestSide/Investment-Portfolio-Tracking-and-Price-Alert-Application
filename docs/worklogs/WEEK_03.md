# Week 3 worklog — TV1/TV2 system integration

Date: 2026-12-22. Branch: integration/week-3.

## Integration work completed

- Created the integration branch from origin/main and merged origin/feature/portfolio and origin/feature/market-alert with two non-fast-forward merge commits. Both feature histories are preserved.
- Reconciled shared README, API contract, data contract, and Week 3 worklog conflicts.
- Completed LatestPrices schema validation on exact asset_id reads. Portfolio reads retain Decimal, use fetched_at for freshness, reject missing or invalid quotes, and never replace missing prices with zero.
- Integrated LatestPrices into Portfolio dashboard valuation, realized/unrealized P&L, unrealized ROI, and snapshots.
- Added system regression coverage for collection to quote storage to Portfolio valuation/snapshot and alert/notification behavior. Local fakes stand in for DynamoDB, S3, and SNS.
- Hardened alert quote validation and stale fetched_at handling, sanitized dependency failures, and disabled one-time rules after trigger.
- Added integration and AWS-boundary status to the handover and evidence documents.

## Verification results

- Full combined pytest with branch-aware coverage: 483 passed, 1 skipped, 0 failed.
- Branch-aware backend coverage: 82%.
- Integration folder: 11 passed, 1 skipped. The skip is the opt-in live AWS test; no usable STS credentials were available.
- Python compileall and pip check passed.
- SAM lint and SAM build passed for the TV1 Portfolio template.
- Frontend npm ci and npm run build passed.
- git diff --check passed.

Mock-backed tests do not prove live AWS access. The AWS readiness script could not obtain STS identity; no live LatestPrices read or cross-account permission check was performed. No AWS resources or policies were modified.

## Remaining TV2 and deployment work

TV2 AlertEvaluationService does not yet use TV1's PortfolioReadAdapter for portfolio-scoped rule authorization. Alert management API and proposed owner GSIs remain unfinished; AlertRulesRepository uses Scan. AlertHistory implementation fields differ from parts of the proposed contract, and SNS Standard delivery is at-least-once. Freshness/calendar values and live permissions need joint review.

TV2-published AWS artifacts remain under docs/evidence/week3/ and are not re-verified by this integration run. The integration branch is a candidate for PR/review; it is not recorded as merged into main or deployed.

See evidence/week-3/README.md, SYSTEM_INTEGRATION.md, VERIFICATION.md, AWS_READINESS.md, and KNOWN_LIMITATIONS.md for details.