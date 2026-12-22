# Week 3 TV1 implementation evidence

This directory records local implementation and verification evidence for the
TV1 portfolio work. It does not represent an AWS deployment.

- [Verification](VERIFICATION.md): current branch, test, coverage and SAM results.
- [AWS readiness](AWS_READINESS.md): sanitized credentials and LatestPrices
  access status.
- [API handler results](API_TEST_RESULTS.md): route regression coverage and
  local-only limits.
- [Coverage report](COVERAGE_REPORT.txt) and [pytest results](PYTEST_RESULTS.txt).
- [Implementation status](IMPLEMENTATION_STATUS.md),
  [integration status](INTEGRATION_STATUS.md), [known limitations](KNOWN_LIMITATIONS.md),
  and [deployment preparation](DEPLOYMENT_GUIDE.md).

The 2026-12-22 verification started from `63c9f04` on `feature/portfolio`.
No TV2 source was changed, no AWS resources were deployed or modified, and no
merge to `main` was performed.
