# Week 2 verification (updated)

Run date: 2026-12-18 (Asia/Bangkok). Branch: `feature/portfolio`, based on
local HEAD `c9ed192a8023bbcc1cf26eab186b387fb8d51cd9` before these uncommitted
changes.

## Actual checks

| Command | Result |
|---|---|
| `.venv\Scripts\python.exe -m pytest -q` | PASS: 119 passed in 8.80s |
| `.venv\Scripts\python.exe -m compileall -q backend tests scripts` | PASS |
| `.venv\Scripts\python.exe -m pip check` | PASS: No broken requirements found |
| `git diff --check` | PASS (exit 0); Git emitted line-ending conversion warnings only |
| PowerShell parser over `scripts/**/*.ps1` | PASS |
| `pytest --cov=...` | NOT AVAILABLE: pytest-cov flags are not installed |
| SAM template validation/build | NOT RUN: `sam` CLI unavailable |
| Frontend build | NOT RUN: `node`/`npm` unavailable |
| AWS integration/deploy | NOT RUN: AWS CLI/session not available; no resources deployed |

The earlier week-2 baseline was 97 passing tests. The current local suite has
119 passes (22 additional tests); these are local tests using in-memory or
fake AWS clients. They do not establish live DynamoDB transaction behavior,
API Gateway/Cognito behavior, scheduler operation, SNS delivery, or deployed
security configuration. The attempted coverage command failed because the
coverage pytest plugin is absent; no coverage percentage is claimed here.

## Scope

The contract at `docs/contracts/DATA_CONTRACT.md` remains a proposal for TV2's
Alert Engine schemas and behavior. The newer TV1 portfolio adapter and
LatestPrices reader are covered by unit tests, but no TV2 source or TV2 table
was modified. Refer to `evidence/week-3/` for implementation and integration
limits.
