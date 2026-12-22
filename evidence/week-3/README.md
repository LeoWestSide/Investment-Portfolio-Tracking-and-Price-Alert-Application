# Week 3 system integration evidence

Branch: integration/week-3, based on origin/main at 50a7efb209ae7d12076988c4a8a79c875a0c7d47.

Source refs integrated:
- TV1 origin/feature/portfolio at 8547fcd37f9dd803978f168eedcf15a5d964a912
- TV2 origin/feature/market-alert at ce3f88c76d00a24a757ded87bee2dd677ceb8947

## Verification summary

Full pytest ran from 2026-12-22 12:01:05Z to 12:01:24Z. Integration tests ran from 12:01:24Z to 12:01:25Z.

- Full pytest with branch-aware coverage: 483 passed, 1 skipped, 0 failed.
- Total branch-aware backend coverage: 82%.
- Integration tests: 11 passed, 1 skipped. The skip is the opt-in live AWS test; no usable STS credentials were available.
- Python compileall and pip check passed.
- SAM lint and SAM build passed for the TV1 Portfolio template.
- Frontend npm ci and production build passed.
- git diff --check passed.
- AWS CLI and SAM CLI are installed. STS identity and live LatestPrices reads could not be verified.

The system workflow tests use production Python modules and in-memory fakes for DynamoDB, S3, and SNS. They are mock integration evidence, not proof of live AWS access. TV2's previously published AWS screenshots are linked under docs/evidence/week3; this work did not re-query or change those resources.

## Evidence files

- SYSTEM_INTEGRATION.md: merge graph, resolved shared files, integrated workflows, and boundaries
- INTEGRATION_TEST_RESULTS.txt: cross-system test output and AWS skip reason
- PYTEST_RESULTS.txt: full test output
- COVERAGE_REPORT.txt: branch-aware module coverage
- BUILD_RESULTS.txt: compile, dependency, SAM, and frontend results
- AWS_READINESS.md: credential and live access status
- KNOWN_LIMITATIONS.md: unresolved integration and runtime boundaries
- docs/evidence/week3/: TV2-published deployment artifacts, not re-run here