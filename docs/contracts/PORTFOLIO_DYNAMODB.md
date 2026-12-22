# TV1 DynamoDB schema and access patterns

Status: implementation baseline and proposed deployment shape for the TV1
portfolio stack. No live AWS table schema was inspected as part of this work.
`infrastructure/portfolio.yaml` creates stack-scoped tables and does not
modify the TV2-owned `LatestPrices` table.

## Tables

| Table | Partition key | Sort key | Writer | Access path |
|---|---|---|---|---|
| Portfolios | `portfolio_id` String | none | TV1 | GetItem by ID; owner listing through `OwnerPortfoliosIndex` |
| Transactions | `portfolio_id` String | `transaction_id` String | TV1 | Query by portfolio; optional asset filter in application; pages all results |
| PortfolioSnapshots | `portfolio_id` String | `timestamp` UTC ISO-8601 String | TV1 | Query by portfolio in ascending time order; pages all results |
| LatestPrices | `asset_id` String | none | TV2 | TV1 performs strongly consistent GetItem by canonical ID only |

`OwnerPortfoliosIndex` is a TV1 GSI: PK `owner_id` String, SK
`owner_portfolio_sort` String (currently the opaque portfolio ID), projection
ALL. It supports owner-filtered list calls without Scan. GSI reads are
eventually consistent. Direct ownership decisions use a strongly consistent
base-table GetItem. Existing/legacy items without `owner_id` are intentionally
not listed through this index and cannot pass owner authorization.

## Item shapes

### Portfolios

```json
{
  "portfolio_id": "p-opaque-001",
  "owner_id": "principal-from-authorizer",
  "owner_portfolio_sort": "p-opaque-001",
  "name": "Long term",
  "currency": "USD",
  "cash_balance": 500.00,
  "holdings": {
    "stock:AAPL": {
      "quantity": 2,
      "remaining_cost_basis": 220.00,
      "average_cost": 110.00,
      "currency": "USD"
    }
  },
  "version": 3,
  "transaction_count": 2
}
```

Financial values use DynamoDB Number / Python `Decimal`. A portfolio write
increments `version`; transaction writes atomically update the portfolio and
put the ledger item guarded by the observed version and unique transaction ID.
`transaction_count` is incremented in the same transaction and lets a rename
increment `version` without making a never-traded portfolio undeletable. Legacy
items without `transaction_count` are deletable only when `version` is zero and
holdings are empty, preventing deletion of old settled trade history.

### Transactions

```json
{
  "portfolio_id": "p-opaque-001",
  "transaction_id": "client-stable-idempotency-key",
  "asset_id": "stock:AAPL",
  "transaction_type": "BUY",
  "quantity": 2,
  "unit_price": 110.00,
  "fee": 0,
  "currency": "USD",
  "executed_at": "2026-12-18T09:00:00.000000Z",
  "created_at": "2026-12-18T09:00:01.000000Z"
}
```

### PortfolioSnapshots

```json
{
  "portfolio_id": "p-opaque-001",
  "timestamp": "2026-12-18T09:00:00.000000Z",
  "holdings": [
    {"asset_id": "stock:AAPL", "quantity": 2, "remaining_cost_basis": 220.00,
     "average_cost": 110.00, "currency": "USD"}
  ],
  "total_value": 240.00,
  "currency": "USD"
}
```

Snapshot writes condition on the timestamp not already existing. Scheduled
EventBridge retries use the scheduled event time as the sort key, making a
re-delivery a duplicate rather than a second snapshot. Snapshots represent
holdings valuation only; cash and deposits/withdrawals are not included in
performance returns.

## Access patterns and consistency

| Operation | DynamoDB operation | Consistency / pagination |
|---|---|---|
| Create portfolio | Conditional PutItem on absent `portfolio_id` | Atomic uniqueness |
| Get portfolio / authorize owner | GetItem by `portfolio_id` | Strongly consistent |
| List current user's portfolios | Query `OwnerPortfoliosIndex` by `owner_id` | Eventually consistent; paginated |
| Snapshot scheduler enumerate portfolios | Scan Portfolios | Paginated; operationally bounded only by Lambda timeout |
| Read portfolio ledger | Query Transactions by `portfolio_id` | Strongly consistent; paginated |
| Apply trade | TransactWriteItems: versioned portfolio Update + conditional transaction Put | Atomic; duplicate ID conflicts; caller retries same ID after version conflict |
| Read snapshot history | Query PortfolioSnapshots by `portfolio_id` | Strongly consistent; ascending and paginated |
| Read LatestPrices | GetItem by exact `asset_id` | Strongly consistent; read-only; never scans |

## Size, growth, and migration

DynamoDB items are limited to 400 KB. The current aggregate keeps all holdings
inside one Portfolio item, and each snapshot copies the holdings list. A very
large number of assets can exceed this limit; the current shape is suitable
for a course MVP but needs a separate Holdings table before unbounded growth.
Transactions are separate items and can grow without expanding the Portfolio
item, although reading/rebuilding an account still reads the portfolio's
ledger pages. Snapshot retention/TTL has not been agreed and is not enabled.

The GSI is additive and does not change the base key. For an existing table,
deploying `OwnerPortfoliosIndex` is an online GSI update, but first verify the
actual deployed table and capacity/state. Populate `owner_id` and
`owner_portfolio_sort` for only verified owners; keep legacy ownerless records
unlisted. Rollback is to remove the application query dependency and continue
using an approved owner lookup path; do not delete the GSI or rewrite base
items during rollback. Back up/export data before any aggregate migration.
The supplied SAM template uses stack-scoped table names and `Retain` policies;
it is not a migration template for existing shared tables.

## Deployment and authorization assumptions

The API authorizer supplies the principal; request JSON cannot choose it. The
Lambda's existing Learner Lab role needs only the required DynamoDB actions on
the three TV1 tables and read-only `GetItem` on the configured LatestPrices
table, plus CloudWatch logging. It must not be granted writes to LatestPrices.
The Alert Engine receives a sanitized `PortfolioReadAdapter` view; service
integration must enforce owner identity before calling it. Cost basis is
omitted unless explicitly requested by a trusted caller.
