# Investment Portfolio Tracking and Price Alert Application

## Project Information

- Course: Cloud Computing
- Group: Domain Apps
- Semester: HK1 2026-2027
- Supervisor: Huynh Xuan Phung
- Platform: AWS Learner Lab

## Objective

Build a serverless application for tracking stock and cryptocurrency
portfolios, calculating profit and loss, storing historical market data, and
sending conditional price alerts. No real trading is performed.

## System Architecture

This is the target architecture. Portfolio API and the TV2 evaluator/worker
exist in source; a TV2 alert management API is not implemented in this
repository snapshot.

```mermaid
flowchart TD
    User[Web Dashboard] --> API[API Gateway]
    API --> Portfolio[Portfolio Lambda]
    API --> AlertAPI[Alert API Lambda]
    Portfolio --> DB1[(Portfolio DynamoDB)]
    Portfolio --> Prices[(LatestPrices)]
    Schedule[EventBridge] --> Collector[Collector Lambda]
    Collector --> Market[External Market API]
    Market --> Collector
    Collector --> Prices
    Collector --> S3[(S3 Price History)]
    Collector --> Engine[Alert Evaluator]
    AlertAPI --> Rules[(AlertRules)]
    Engine --> Rules
    Engine --> History[(AlertHistory)]
    Engine --> SNS[Amazon SNS]
    SNS --> Email[Email Notification]
```

## Team Ownership

- **TV1 â€” Tráº§n Biá»ƒu HÆ°Æ¡ng (24110088):** portfolio transaction ledger,
  cost-basis accounting, valuation and analytics.
- **TV2 â€” NgÃ´ Tráº§n NgÃ¢n ÄÃ´ (24110234):** market data and price alerts. Current
  work is on `feature/market-alert`; its deployment evidence is retained under
  `docs/evidence/week2/` and `docs/evidence/week3/`.

TV2 owns `LatestPrices`, alert rules, collection, and notifications. TV1 reads
market prices only through an adapter boundary. Source ownership remains split
between `backend/portfolio/` and the TV2-owned market data and alert modules.

## Repository Structure

```text
backend/portfolio/    TV1 portfolio CRUD/API, ledger, snapshots and analytics
backend/market_data/  TV2-owned market-data module
backend/alerts/       TV2-owned price-alert module
tests/portfolio/      TV1 unit and contract tests
tests/alerts/         TV2 alert engine and notification tests
tests/collector/      TV2 collector tests
tests/integration/    cross-system contract and workflow tests
tests/fixtures/       Shared contract fixtures
docs/contracts/       Shared TV1/TV2 data and API contracts
docs/reports/         Technical and acceptance reviews
evidence/week-1/      Week 1 report and verification artifacts
evidence/week-3/      Combined integration verification artifacts
docs/evidence/week3/  TV2 AWS deployment screenshots and records
```

## Week 1 Implementation Status

TV1 has implemented portfolio CRUD at the service/repository layer, validated
BUY/SELL transactions, an in-memory account ledger, and a DynamoDB account
repository that atomically writes the portfolio aggregate and transaction row
with a version guard. Weighted average cost, realized and unrealized P&L,
valuation, price freshness checks, performance and risk analytics, long-only
Markowitz optimization, and portfolio snapshots with history-based metrics
are also implemented. Financial calculations use `Decimal`; statistical
analytics use synthetic test fixtures.

The versioned DynamoDB account schema is implemented and mock-tested, but its
additional `name`, `currency`, `cash_balance`, `holdings`, and `version`
attributes need deployment/migration agreement before use with a real table.
The older transaction-only adapter remains available for ledger reads and
does not provide aggregate atomicity; production trade writes must use
`DynamoDBPortfolioAccountRepository`. A local API Gateway proxy handler is
implemented in `backend/portfolio/api.py`; it takes the authenticated owner
from API Gateway authorizer context and validates request/response data.
Configure and verify deployed routes and authorizer separately. Snapshot
valuation covers held assets only; cash flows are not modeled. TV1 to TV2
contract integration uses local fakes; live cross-account portfolio/price
access remains unverified.

## AWS Constraints

- Regions: `us-east-1` or `us-west-2`.
- Use the existing Learner Lab role; do not create IAM users or roles.
- Keep S3 private, tag resources, commit no credentials, monitor cost and
  clean up resources.
- TV2 AWS deployment evidence is retained in `docs/evidence/week2/` and
  `docs/evidence/week3/`. No AWS resource was deployed during this integration
  work; live cross-account integration remains unverified.

## Local Environment and Setup

The audited environment uses Windows and Python 3.12.10. Python 3.12 is the
supported local version. From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -m pip check
```

Ubuntu reproduction commands are:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
.venv/bin/python -m pip check
```

Ubuntu is not yet verified for this implementation.

## Testing and Reproduction

Run the full test suite and Python compilation checks from the repository root.

```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m compileall -q backend tests scripts
```

See `evidence/week-3/README.md` for current combined-suite results. Unit and
integration tests use local fakes at external service boundaries; they do not
claim live AWS integration or empirical market performance.

## Evidence and Technical Reports

- [Week 1 evidence guide](evidence/week-1/README.md)
- [Requirements traceability](evidence/week-1/REQUIREMENTS_TRACEABILITY.md)
- [Week 1 progress](evidence/week-1/WEEK_1_PROGRESS.md)
- [Technical audit](evidence/week-1/TECHNICAL_AUDIT.md)
- [TV1 handover](docs/HANDOVER_TV1.md)
- [Portfolio DynamoDB schema](docs/contracts/PORTFOLIO_DYNAMODB.md)
- [Portfolio API and deployment](docs/contracts/PORTFOLIO_API.md)
- [Learner Lab deployment guide](docs/PORTFOLIO_AWS_DEPLOYMENT.md)
- [Week 2 TV2 Alert Engine handover](docs/HANDOVER_TV2.md)
- [TV1 technical audit](docs/reports/TV1_TECHNICAL_AUDIT.md)
- [Shared data contract](docs/contracts/DATA_CONTRACT.md)
- [Shared API contract](docs/contracts/API_CONTRACT.md)

## Integration status

- `infrastructure/portfolio.yaml`, API/snapshot Lambda entry points, the
  portfolio read adapter, and React/Vite dashboard are implemented; SAM lint,
  local build, and frontend production build have local evidence. TV2's
  collector/alert deployment evidence is retained separately. A live integrated
  Portfolio + Alert Engine AWS run is not claimed.
- Verify API Gateway routes/authorizer and required LabRole permissions in an
  approved test stack.
- Review the additive owner GSI and transaction-count attribute before
  migrating any existing table; run transaction/concurrency checks against
  DynamoDB Local or an approved AWS test table.
- Agree snapshot cadence and cash-flow treatment with TV2; run a credentialed
  LatestPrices read to verify cross-account permissions. Local cross-branch
  adapter and alert workflow coverage is tracked in Week 3 evidence.
- Run locked dependency and frontend builds on CI/Linux before release.

No real trading, foreign-exchange conversion, or deposits/withdrawals are
modeled. TV2 deployment evidence is distinct from the local cross-system tests.

## TV2 Market Data and Alerts status

- Phase 0 - Project Foundation: Completed.
- Phase 1 - Application implementation and AWS deployment: In progress.
- TV1 - Portfolio and Analytics: Development and integration in progress.
- TV2 - Market Data and Alerts:
  - Market data collection deployed and verified on AWS.
  - Alert evaluation and notification processing deployed.
  - EventBridge scheduling configured.
  - End-to-end alert-to-email flow successfully tested.
  - CloudWatch monitoring dashboard configured.
  - Week 3 AWS evidence collected.
  - Automated alert tests passed.

`integration/week-3` combines the TV1 Portfolio and TV2 Market Data/Alerts
for review. After this work is merged through the repository process, `main`
is the integrated baseline. Week 3 evidence records the local verification
results and the AWS checks still awaiting an authorized session.
