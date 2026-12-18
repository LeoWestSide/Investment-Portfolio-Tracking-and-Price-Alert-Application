# Week 3 verification

Run date: 2026-12-18 (Asia/Bangkok). Working branch: `feature/portfolio`.
Starting feature baseline: commit `c653840`.

## Checks run

| Check | Result |
|---|---|
| Feature branch pytest with branch coverage | PASS: 120 passed; `backend.portfolio` coverage 78% |
| Fetched `origin/main` archive pytest | PASS: 251 passed, 1 skipped; AWS integration disabled |
| Fetched `origin/feature/market-alert` archive pytest | PASS: 314 passed, 1 skipped; AWS integration disabled |
| `compileall -q backend tests scripts` | PASS |
| `pip check` | PASS: No broken requirements found |
| `git diff --check` | PASS (line-ending conversion warnings only) |
| PowerShell parser over `scripts/**/*.ps1` | PASS |
| `npm ci` | PASS: 72 packages installed; npm audit reports 0 vulnerabilities |
| `npm run build` | PASS: Vite 7.3.8 production bundle built |
| `sam validate --lint --template-file infrastructure/portfolio.yaml` | PASS: valid SAM template |
| `sam build --template-file infrastructure/portfolio.yaml` | PASS: both Lambda packages built |
| AWS CLI `sts get-caller-identity` | NOT AVAILABLE: no usable credentials; output was reduced to a boolean |
| AWS API/DynamoDB/scheduler checks | NOT RUN: no usable AWS credentials and no deployment |

`pytest-cov` was installed into `.venv` for this verification only; it is not
a runtime dependency. UI dependencies are locked in
`frontend/portfolio/package-lock.json`. The versions used were Python 3.12.10,
Node.js 26.15.1 LTS (portable binary in TEMP), AWS SAM CLI 1.175.0 (temporary
virtualenv), and AWS CLI 2.44.3 (current-user installation).

The `main` and `feature/market-alert` source trees were exported from fetched
Git refs into TEMP and tested without checkout or source edits. In both refs,
`tests/integration/test_latest_prices_aws.py` was skipped because AWS
integration tests are disabled. The feature branch count is 23 above the
earlier 97-test baseline. Main and alert branch totals include TV2 tests and
are not a TV1-only delta. New DynamoDB and Lambda tests use fakes/mocks; no
DynamoDB Local or AWS-backed result is claimed.

SAM build ran in local builder mode; Docker is unavailable, so no container
invoke was run. SAM lint initially found malformed unquoted `{id}` API paths,
DynamoDB tag shape and log-group retention warnings; these were corrected,
then lint and build passed. Frontend build initially found a nullable Chart.js
tooltip type; it was corrected before the successful build.

## Remote status

`git fetch --all --prune` succeeded. The verified continuation is committed
and pushed to `origin/feature/portfolio`; no merge to `main` occurred. See the
repository branch history for the final commit hash.
