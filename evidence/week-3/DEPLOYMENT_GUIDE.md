# Deployment readiness

No deployment was performed. For the parameter checklist, SAM command,
Learner Lab role permissions, smoke test, snapshot behavior and retention
notes, see [the TV1 AWS deployment guide](../../docs/PORTFOLIO_AWS_DEPLOYMENT.md).

Before any deployment, verify an active Learner Lab session and existing
LabRole/Cognito pool; agree `LatestPricesTableName`, the exact dashboard CORS
origin, snapshot cadence and stock/crypto freshness limits; review the SAM
changeset in `us-east-1`; and confirm the LabRole permissions against the
actual lab boundary. The current environment has no usable AWS credentials.
Only the user should approve and run deployment after reviewing resource names
and permission scope.
