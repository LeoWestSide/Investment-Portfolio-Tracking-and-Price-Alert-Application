# Known integration limitations

- The session had no usable AWS credentials. STS identity, account alignment, live LatestPrices GetItem, and cross-account IAM/resource-policy access remain unverified. No AWS policy or resource was changed.
- Unit and system integration tests use in-memory AWS boundary fakes. They verify application behavior but do not establish live AWS reachability, deployed authorizer behavior, DynamoDB transaction semantics, scheduler retries, or CloudWatch behavior.
- TV1's PortfolioReadAdapter enforces owner and holding checks, but TV2's AlertEvaluationService does not yet call it. Portfolio-scoped alert authorization is therefore not end-to-end integrated.
- TV2's alert management API is not implemented in this snapshot. Proposed owner GSIs are not provisioned; AlertRulesRepository currently uses Scan.
- AlertHistory code uses attempts, lease, lock token, and last_error. Proposed idempotency_key, notification_attempts, and TTL fields are not implemented. The evaluator creates random event IDs. SNS Standard delivery is at-least-once; notification lease/state handling does not prove exactly-once delivery under all failure windows.
- TV1's Portfolio GetItem requests ConsistentRead=True. TV2's shared LatestPricesRepository currently uses exact-key GetItem without setting ConsistentRead. Confirm whether the alert path requires strong consistency.
- Freshness limits and stock market-calendar policy require coordinated deployment values. Portfolio applies fetched_at age; the alert evaluator checks both fetched_at and timestamp.
- SAM build covers only the TV1 Portfolio template in this repository. No combined TV1/TV2 deployment, resource creation, or live integration was run.
- Frontend verification is a TypeScript/Vite production build. Browser, accessibility, and live API checks were not run.
- Integration branch has not yet been merged into main; a review/PR may be required by repository policy.