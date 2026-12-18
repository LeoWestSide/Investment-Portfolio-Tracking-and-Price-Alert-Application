# Remaining validation limits

- No AWS credentials are currently usable (`sts get-caller-identity` failed;
  command output was reduced to `AWS credentials available=False`). No AWS
  resources were created, changed, or deleted. No default AWS region is
  configured in the CLI profile.
- SAM lint/build pass locally, but the LabRole's real permissions and boundary
  were not read or verified. The stack uses the supplied role on both
  functions; CloudFormation does not create a role or least-privilege policy.
- No DynamoDB Local/AWS transaction rollback, OCC contention, or live
  portfolio/latest-price integration test was run.
- API handler tests use API Gateway-shaped events and in-memory repositories;
  they do not test a deployed Cognito authorizer, Gateway routes, CORS, or HTTP.
- Transaction IDs prevent duplicate writes, but a same-key replay currently
  returns `409` rather than the original success response. Clients can safely
  avoid a second ledger mutation, but must reconcile the response against the
  transaction history.
- Scheduler retries, CloudWatch logs/metrics, and snapshot persistence were
  not run in AWS.
- Frontend production build passes, but no browser, accessibility, or live API
  test was performed. npm reported the esbuild postinstall script as blocked
  by install-script policy; the production build nevertheless completed.
- No Docker CLI is installed; SAM local invoke/container build was not run.
- Coverage is 78% for `backend.portfolio`; API is 71%, Lambda handlers 48%,
  and `cost_basis.py` is 0%. Coverage is not complete end-to-end assurance.
- `feature/portfolio` is pushed but unmerged; `main` lacks TV1 Portfolio
  implementation. The TV1/TV2 branch histories diverge.
