# TV2 – Week 2 Deployment Evidence

## 1. AWS Environment

- AWS Account: 184727897271
- Region: us-east-1
- Lambda execution role: LabRole

## 2. Price Collector Lambda

- Function: TV2-PriceCollector
- Runtime: Python 3.13
- Handler: backend.collector.collector_lambda.lambda_handler
- Memory: 256 MB
- Timeout: 90 seconds

### Latest successful execution

- Date: 2026-12-17 (UTC)
- Total assets: 4
- Successful: 4
- Failed: 0

Assets:
- stock:AAPL
- stock:TSLA
- crypto:BTC
- crypto:ETH

Evidence to attach:
- [ ] Screenshot of successful Lambda test result
- [ ] Screenshot of CloudWatch logs showing all four assets succeeded

## 3. DynamoDB

Table: LatestPrices

- Region: us-east-1
- Billing mode: PAY_PER_REQUEST
- Partition key: asset_id

Evidence to attach:
- [ ] Screenshot showing table status ACTIVE
- [ ] Screenshot of stored price records

## 4. S3 Price History

Bucket: investment-portfolio-price-history-184727897271

- Region: us-east-1
- Public access: Blocked
- Format: JSON
- Object prefix: price-history/

Previously observed objects:
- stock:AAPL – 2 objects
- stock:TSLA – 2 objects
- crypto:BTC – 1 object
- crypto:ETH – 1 object

Evidence to attach:
- [ ] Screenshot of S3 objects under price-history/

## 5. EventBridge Schedule

- Rule: TV2-PriceCollector-5min
- Schedule: rate(5 minutes)
- State: ENABLED
- Target: TV2-PriceCollector

Evidence to attach:
- [ ] Screenshot of EventBridge rule configuration
- [ ] Screenshot of configured Lambda target
- [ ] Screenshot of CloudWatch logs showing automatic invocation

## 6. Deployment Conclusion

The TV2 Price Collector has been deployed to AWS.
A successful execution collected prices for all four configured assets.
The EventBridge rule is enabled and configured to trigger the collector every five minutes.

Screenshots and additional verification outputs should be added before final submission.
EOFcat > docs/evidence/week2/TV2_WEEK2_EVIDENCE.md <<'EOF'
# TV2 – Week 2 Deployment Evidence

## 1. AWS Environment

- AWS Account: 184727897271
- Region: us-east-1
- Lambda execution role: LabRole

## 2. Price Collector Lambda

- Function: TV2-PriceCollector
- Runtime: Python 3.13
- Handler: backend.collector.collector_lambda.lambda_handler
- Memory: 256 MB
- Timeout: 90 seconds

### Latest successful execution

- Date: 2026-12-17 (UTC)
- Total assets: 4
- Successful: 4
- Failed: 0

Assets:
- stock:AAPL
- stock:TSLA
- crypto:BTC
- crypto:ETH

Evidence to attach:
- [ ] Screenshot of successful Lambda test result
- [ ] Screenshot of CloudWatch logs showing all four assets succeeded

## 3. DynamoDB

Table: LatestPrices

- Region: us-east-1
- Billing mode: PAY_PER_REQUEST
- Partition key: asset_id

Evidence to attach:
- [ ] Screenshot showing table status ACTIVE
- [ ] Screenshot of stored price records

## 4. S3 Price History

Bucket: investment-portfolio-price-history-184727897271

- Region: us-east-1
- Public access: Blocked
- Format: JSON
- Object prefix: price-history/

Previously observed objects:
- stock:AAPL – 2 objects
- stock:TSLA – 2 objects
- crypto:BTC – 1 object
- crypto:ETH – 1 object

Evidence to attach:
- [ ] Screenshot of S3 objects under price-history/

## 5. EventBridge Schedule

- Rule: TV2-PriceCollector-5min
- Schedule: rate(5 minutes)
- State: ENABLED
- Target: TV2-PriceCollector

Evidence to attach:
- [ ] Screenshot of EventBridge rule configuration
- [ ] Screenshot of configured Lambda target
- [ ] Screenshot of CloudWatch logs showing automatic invocation

## 6. Deployment Conclusion

The TV2 Price Collector has been deployed to AWS.
A successful execution collected prices for all four configured assets.
The EventBridge rule is enabled and configured to trigger the collector every five minutes.

Screenshots and additional verification outputs should be added before final submission.

## 7. Collected Evidence Files

| Evidence file | Description | Status |
|---|---|---|
| `collector_latest_execution.log` | CloudWatch execution logs | Collected |
| `latest_prices_scan.json` | DynamoDB LatestPrices records | Collected |
| `s3_price_history_objects.json` | S3 historical price objects | Collected |
| `eventbridge_rule.json` | EventBridge schedule configuration | Collected |
| `eventbridge_targets.json` | EventBridge Lambda target | Collected |
| `collector_lambda_permission.json` | Lambda invocation permission | Collected |

## 8. Verified Results

- [x] Collector successfully collected 4/4 assets.
- [x] Two successful automatic executions approximately 5 minutes apart.
- [x] DynamoDB LatestPrices contains 4 records.
- [x] S3 contains 14 historical JSON objects.
- [x] EventBridge rule is ENABLED with rate(5 minutes).
- [x] EventBridge target points to TV2-PriceCollector.
- [x] Lambda resource policy allows the EventBridge rule to invoke the function.

## 9. Remaining Evidence

- [ ] Screenshots from AWS Console for presentation/submission.
- [ ] Final review of evidence files before Git commit.
