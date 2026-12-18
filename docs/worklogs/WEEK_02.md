# Week 2 - TV2 Worklog

## 1. Work Period

- Period: 2026-12-14 to 2026-12-17
- Role: TV2 - Market Data & Alerts
- Contributor: LeoWestSide
- Total hours: Approximately 14 hours (estimated)

## 2. Completed Work

### Price Collector
- Deployed TV2-PriceCollector Lambda to AWS.
- Configured Python 3.13 runtime and Lambda handler.
- Configured 256 MB memory and 90-second timeout.
- Verified two successful executions.
- Each execution processed 4 assets with 0 failures.

### DynamoDB
- Verified LatestPrices table.
- Confirmed PAY_PER_REQUEST billing mode.
- Confirmed asset_id partition key.
- Verified 4 stored asset records.

### S3 Price History
- Verified private S3 bucket configuration.
- Confirmed public access blocking settings.
- Verified 14 JSON history objects under price-history/.
- Verified four asset-specific folders:
  - crypto:BTC/
  - crypto:ETH/
  - stock:AAPL/
  - stock:TSLA/

### EventBridge
- Configured TV2-PriceCollector-5min schedule.
- Verified rate(5 minutes) and ENABLED state.
- Verified Lambda target and invocation permission.

### SNS Notification
- Verified InvestmentPortfolioAlerts SNS topic.
- Confirmed email subscription.
- Received a test notification email.

### Testing and Evidence
- Collected CloudWatch execution logs.
- Exported DynamoDB records.
- Exported S3 object listing.
- Exported EventBridge rule and target configuration.
- Collected Lambda invocation permission evidence.
- Captured AWS Console screenshots for Lambda, CloudWatch, DynamoDB, S3, and SNS.
- Restored Week 2 evidence files to the local repository.

### Team Integration Status
- TV1 Portfolio API: Completion reported by the TV1 member.
- TV2 Price Pipeline: Deployed and verified independently on AWS.

## 3. Test Results

- Collector executions: 2
- Assets processed per execution: 4
- Successful asset operations: 8
- Failed asset operations: 0
- LatestPrices records: 4
- S3 history objects: 14
- S3 asset-specific folders: 4
- EventBridge schedule: ENABLED
- SNS email subscription: Confirmed