# Week 3 verification

Run date: 2026-12-18 (Asia/Bangkok). Working branch: `feature/portfolio`.
Starting local HEAD: `c9ed192a8023bbcc1cf26eab186b387fb8d51cd9`.

## Checks run

| Check | Result |
|---|---|
| `feature/portfolio`: `.venv\Scripts\python.exe -m pytest -q` | PASS: 119 passed in 8.80s |
| Fetched `origin/main` archive: `.venv\Scripts\python.exe -m pytest -q -rs` | PASS: 251 passed, 1 skipped; AWS integration test disabled |
| Fetched `origin/feature/market-alert` archive: same command | PASS: 314 passed, 1 skipped; AWS integration test disabled |
| `.venv\Scripts\python.exe -m compileall -q backend tests scripts` | PASS |
| `.venv\Scripts\python.exe -m pip check` | PASS: No broken requirements found |
| `git diff --check` | PASS (exit 0); line-ending conversion warnings were reported |
| PowerShell parser over all `scripts/**/*.ps1` | PASS |
| `pytest --cov=backend.portfolio ...` | NOT RUN successfully: pytest reports unknown `--cov` options (pytest-cov absent) |
| SAM validate/build | NOT RUN: SAM CLI not installed |
| React/Vite build | NOT RUN: Node.js/npm not installed |
| AWS CloudFormation/API/ DynamoDB/Scheduler checks | NOT RUN: no AWS CLI/session; no deployment |
| `git push origin feature/portfolio` | PASS: pushed `18751ea` to `origin/feature/portfolio` |
| `git fetch --all --prune` | PASS after push; updated `origin/main` to `50a7efb` and `origin/feature/market-alert` to `69480a7` |

The feature branch tests run in the working tree. The `main` and
`feature/market-alert` source trees were exported from fetched Git refs into
the system temp directory and tested there, without checkout or source edits.
New DynamoDB/Lambda tests use fakes/mocks. In both fetched refs,
`tests/integration/test_latest_prices_aws.py` was skipped because AWS
integration tests are disabled. There is no DynamoDB Local or AWS-backed
execution result in this evidence. Compared with the earlier TV1 baseline of
97 passes, the current feature branch has 119 passes (+22); the larger main
and alert-branch counts include their TV2 unit tests and should not be
compared as a TV1-only delta.

## Tool availability

`aws`, `sam`, `node`, and `npm` were not found in PATH. No infrastructure was
created, deployed, or deleted. Coverage could not be measured because the
pytest coverage plugin is not installed. GitHub fetch and push succeeded on a
later retry; see commit refs above.
