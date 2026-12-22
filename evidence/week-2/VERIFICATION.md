# Week 2 shared contract and current verification

The contract itself remains a proposal for TV2; its schema/state decisions
are not all implemented or agreed. See `docs/contracts/DATA_CONTRACT.md` and
`docs/HANDOVER_TV2.md`.

Current verification run: 2026-12-18 (Asia/Bangkok), branch
`feature/portfolio` based on `c653840`.

| Check | Result |
|---|---|
| TV1 Python suite with branch coverage | 120 passed; backend/portfolio coverage 78% |
| `compileall -q backend tests scripts` | PASS |
| `pip check` | PASS |
| SAM `validate --lint` | PASS |
| SAM `build` | PASS, local mode; no AWS deploy or container invocation |
| Frontend `npm ci` + `npm run build` | PASS; no npm audit vulnerabilities reported |
| AWS integration | NOT RUN: no usable AWS credentials; no resources deployed |

This supersedes the earlier 97-test baseline and interim 119-test count.
Exact output and scope limits are recorded in `evidence/week-3/`.
