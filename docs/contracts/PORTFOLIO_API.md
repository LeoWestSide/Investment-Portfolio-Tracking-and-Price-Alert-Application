# TV1 Portfolio API

The API is implemented as an API Gateway Lambda proxy handler in
`backend/portfolio/api.py`. The SAM template adds Cognito user-pool auth to
all routes and leaves CORS preflight unauthenticated. Local handler tests do
not prove a deployed API is configured correctly.

## Routes

| Method and path | Request | Success |
|---|---|---|
| `GET /portfolios` | Cognito bearer token | `200`, caller-owned portfolios |
| `POST /portfolios` | `{ "portfolio_id": "p1", "name": "Long term", "currency": "USD", "initial_cash": "1000" }` | `201`, created account |
| `PATCH /portfolios/{id}` | `{ "name": "Retirement" }` | `200`, renamed account |
| `DELETE /portfolios/{id}` | Empty body | `204` if empty and never traded |
| `POST /transactions` | Trade object below | `201`, accepted transaction |
| `GET /portfolios/{id}/transactions` | Cognito bearer token | `200`, caller-owned ledger |
| `GET /portfolios/{id}/pnl` | Cognito bearer token | `200`, current valuation and P&L |
| `GET /portfolios/{id}/performance` | Cognito bearer token | `200`, snapshots and derived metrics |

Example transaction body:

```json
{
  "portfolio_id": "p1",
  "transaction_id": "client-generated-stable-key",
  "asset_id": "stock:AAPL",
  "transaction_type": "BUY",
  "quantity": "10",
  "unit_price": "100.00",
  "fee": "0",
  "currency": "USD",
  "executed_at": "2026-12-18T09:00:00Z"
}
```

For retry safety, provide `transaction_id` in the body or the same
`Idempotency-Key` header on every retry. The transaction ID is the ledger sort
key and a conditional Put prevents duplicate acceptance. Duplicate requests
currently return `409 Conflict` rather than replaying the original response.
If a version conflict is returned, retry with the same key and same request;
the service performs at most three bounded attempts before returning a
retryable conflict.

## Authorization and responses

The principal comes only from API Gateway Cognito claims. Portfolio item
operations read the base item consistently and require exact `owner_id`
match. Missing owner IDs fail closed. Portfolio list queries the owner GSI;
the GSI is eventually consistent. No endpoint accepts owner identity from the
request body or query string.

Amounts are returned as decimal strings. Errors return a JSON `{ "error":
"..." }` body; server errors do not include stack traces. Status mapping:
`200`, `201`, `204`, `400`, `401`, `403`, `404`, `405`, `409`, `503`, `500`.
`409` may include `retryable: true`. CORS allows only the exact origin passed
at deployment; set the SAM `ApiAllowedOrigin` parameter to the deployed UI
origin.

## Local request checks

Run `.\.venv\Scripts\python.exe -m pytest -q tests/portfolio/test_api.py`.
For a deployed smoke test, configure `PORTFOLIO_API_URL` and
`PORTFOLIO_API_TOKEN` in the caller's environment and run
`scripts/test_portfolio_api.ps1`. The script does not print the token. It
performs GET by default; mutation checks require an explicit flag and clean up
only the test portfolio if it is still empty.
