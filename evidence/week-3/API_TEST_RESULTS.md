# Portfolio API handler test results

The API tests call the Lambda proxy handler with API Gateway-shaped events and
an in-memory service/repository. This verifies handler/service behavior; it is
not a network/API Gateway/Cognito integration test.

The tests cover authenticated list/create/rename/delete, caller-derived owner
identity (rejecting a client-supplied owner), required transaction idempotency
key, duplicate transaction conflict (the duplicate is not written, but the
API responds `409` rather than replaying the first success response), oversell
rejection, request validation,
malformed JSON, status mapping, P&L/performance routes, and cross-user denial.
The latest added test checks another user's access against PATCH, DELETE,
transaction history, P&L, performance, and trade creation. Forbidden response
bodies do not include the target portfolio ID.

Result: included in `120 passed` for
`python -m pytest -q --cov=backend.portfolio --cov-branch`. The tests do not
prove deployed Cognito authorizer configuration, CORS, API Gateway route
mapping, IAM, or request behavior over HTTP.
