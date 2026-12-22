# TV2 - Week 2 Deployment Evidence

## 1. AWS Environment

Account identifiers in this repository copy are redacted; the existing deployment screenshots and non-identifier evidence are retained.

- AWS Account: [REDACTED]
- Region: us-east-1
- Lambda execution role: LabRole

## 2. Price Collector Lambda

- Function: TV2-PriceCollector
- Runtime: Python 3.13
- Handler: backend.collector.collector_lambda.lambda_handler
- Memory: 256 MB
- Timeout: 90 seconds

### Execution Results

- Date: 2026-12-16 (UTC)
- Successful executions: 2
- Execution interval: approximately 5 minutes
- Assets processed per execution: 4
- Successful operations per execution: 4
- Failed operations: 0

Assets:
- stock:AAPL
- stock:TSLA
- crypto:BTC
- crypto:ETH

### Console Evidence

- 03-lambda-execution-params-python313.webp
- 04-lambda-general-configuration-256mb.webp

## 3. DynamoDB - LatestPrices

- Region: us-east-1
- Table: LatestPrices
- Status: ACTIVE
- Billing mode: PAY_PER_REQUEST
- Partition key: asset_id (String)
- Verified record count: 4

### Evidence Files

- dynamodb_latest_prices_overview.webp
- latest_prices_scan.json

## 4. S3 Price History

- Bucket: investment-portfolio-price-history-[REDACTED]
- Region: us-east-1
- Public access: Blocked
- Format: JSON
- Object prefix: price-history/
- Verified total: 14 objects

Object distribution:
- stock:AAPL: 4
- stock:TSLA: 4
- crypto:BTC: 3
- crypto:ETH: 3

### Console Evidence

- s3_bucket_block_public_access.png
- s3_price_history_asset_folders.png

### CLI Evidence

- s3_price_history_objects.json

## 5. EventBridge Schedule

- Rule: TV2-PriceCollector-5min
- Schedule: rate(5 minutes)
- State: ENABLED
- Event bus: default
- Target ID: TV2-PriceCollector-Target
- Target Lambda: TV2-PriceCollector

### Lambda Invocation Permission

- Principal: events.amazonaws.com
- Action: lambda:InvokeFunction
- Source ARN: Restricted to TV2-PriceCollector-5min rule

### Evidence Files

- eventbridge_rule.json
- eventbridge_targets.json
- collector_lambda_permission.json

## 6. SNS Notification Experiment

- Topic: InvestmentPortfolioAlerts
- Region: us-east-1
- Protocol: Email
- Subscription status: Confirmed
- Test notification: Successfully received

### Console Evidence

- sns_email_subscription_confirmed.png

## 7. CloudWatch Execution Evidence

- Log Group: /aws/lambda/TV2-PriceCollector
- Collected execution logs for the Price Collector Lambda.
- Verified two successful executions, each processing four assets with zero failures.

### Console Evidence

- 01-cloudwatch-log-group-tv2-pricecollector.webp
- 02-cloudwatch-log-streams-tv2-pricecollector.webp

### Log File

- collector_latest_execution.log

## 8. Overall Evidence and Acceptance Status

### TV2 Deployment

- [x] Price Collector Lambda deployed and execution verified.
- [x] DynamoDB LatestPrices verified.
- [x] S3 Price History objects verified.
- [x] EventBridge schedule and Lambda target verified.
- [x] Lambda invocation permission verified.
- [x] SNS email subscription and test notification verified.
- [x] AWS Console screenshots collected for Lambda, CloudWatch, DynamoDB, S3, and SNS.
- [x] CLI and JSON evidence files collected.

### Team Integration

- TV1 Portfolio API: Completion reported by the TV1 member.
- TV2 Price Pipeline: Independently deployed and verified on AWS.

## 9. Deployment Conclusion

The TV2 Price Collector has been deployed to AWS in us-east-1.

Two successful executions processed all four configured assets, with four successful operations and zero failures per execution.

The LatestPrices DynamoDB table contains four verified records. The S3 price-history prefix contains fourteen JSON objects distributed across four asset-specific folders.

The EventBridge schedule is enabled with a five-minute interval and targets the TV2-PriceCollector Lambda. Its invocation permission is restricted to the corresponding EventBridge rule.

The SNS email subscription was confirmed, and a test notification was successfully received.

CloudWatch logs, CLI exports, JSON configuration evidence, and AWS Console screenshots have been collected.
The TV1 member has reported completion of the separate Portfolio API branch. Both TV1 and TV2 workstreams have reported completion of their respective Week 2 deployment tasks.