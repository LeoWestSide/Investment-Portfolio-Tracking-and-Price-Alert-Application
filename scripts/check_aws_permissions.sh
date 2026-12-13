#!/usr/bin/env bash
# Kiểm tra quyền AWS Learner Lab cho dự án Investment Portfolio (tuần 1 / đầu tuần 2).
# Tạo vài tài nguyên tạm (tên permcheck-<timestamp>), thử dùng rồi xóa. Chi phí gần như bằng 0.
#
# Dùng:  REGION=us-east-1 ./scripts/check_aws_permissions.sh
# Kết quả được lưu vào docs/evidence/W1_aws_permission_check.txt (có Account ID, Region, thời gian).
# Thoát: 0 = mọi mục bắt buộc đạt; 1 = có mục bắt buộc thất bại; 2 = không gọi được AWS.

set -u
cd "$(dirname "$0")/.."
REGION="${REGION:-us-east-1}"
export AWS_DEFAULT_REGION="$REGION" AWS_PAGER=""
OUT="${OUT:-docs/evidence/W1_aws_permission_check.txt}"
mkdir -p "$(dirname "$OUT")"
exec > >(tee "$OUT") 2>&1

TMP="$(mktemp -d)"
if ! IDENT=$(aws sts get-caller-identity --output text --query '[Account,Arn]' 2>"$TMP/err"); then
  echo "Không gọi được AWS: $(head -1 "$TMP/err")"
  echo "-> Learner Lab: bấm Start Lab, mở AWS Details > AWS CLI > Show, dán lại credentials (gồm session token)."
  exit 2
fi
ACCOUNT=$(echo "$IDENT" | cut -f1)
CALLER_ARN=$(echo "$IDENT" | cut -f2)
ID="permcheck-$(date +%s)"
BUCKET="${ID}-${ACCOUNT}"
ROLE_ARN="arn:aws:iam::${ACCOUNT}:role/LabRole"
PASS=0; FAIL=0; WARN=0

echo "===== KIỂM TRA QUYỀN AWS ====="
echo "Thời gian : $(date -u +%Y-%m-%dT%H:%M:%SZ) (UTC)"
echo "Account ID: $ACCOUNT"
echo "Region    : $REGION"
echo "Caller    : $CALLER_ARN"
case "$REGION" in us-east-1|us-west-2) ;; *) echo "CẢNH BÁO: đề bài chỉ cho us-east-1 hoặc us-west-2." ;; esac
echo

# run <required|optional> <tên mục> <lệnh...>
run() {
  local level="$1" name="$2"; shift 2
  local out rc
  out=$("$@" 2>&1); rc=$?
  if [ $rc -eq 0 ]; then
    echo "  [PASS] $name"; PASS=$((PASS+1))
  elif [ "$level" = optional ]; then
    echo "  [WARN] $name -> $(echo "$out" | tail -1 | cut -c1-220)"; WARN=$((WARN+1))
  else
    echo "  [FAIL] $name -> $(echo "$out" | tail -1 | cut -c1-220)"; FAIL=$((FAIL+1))
  fi
  return $rc
}

cleanup() {
  aws events remove-targets --rule "$ID" --ids 1 >/dev/null 2>&1
  aws events delete-rule --name "$ID" >/dev/null 2>&1
  aws scheduler delete-schedule --name "$ID" >/dev/null 2>&1
  aws lambda delete-function --function-name "$ID" >/dev/null 2>&1
  aws sns delete-topic --topic-arn "arn:aws:sns:${REGION}:${ACCOUNT}:${ID}" >/dev/null 2>&1
  aws s3 rm "s3://${BUCKET}" --recursive >/dev/null 2>&1
  aws s3api delete-bucket --bucket "$BUCKET" >/dev/null 2>&1
  aws dynamodb delete-table --table-name "$ID" >/dev/null 2>&1
  aws logs delete-log-group --log-group-name "/aws/permcheck/${ID}" >/dev/null 2>&1
  aws cloudformation delete-stack --stack-name "$ID" >/dev/null 2>&1
  rm -rf "$TMP"
}
trap cleanup EXIT

echo "[1] LabRole"
run optional "đọc được role LabRole" aws iam get-role --role-name LabRole
echo "    (Không tạo IAM user/role mới - đề bài cấm; chỉ dùng LabRole)"

echo "[2] DynamoDB"
if run required "tạo bảng (PAY_PER_REQUEST)" aws dynamodb create-table --table-name "$ID" \
     --attribute-definitions AttributeName=pk,AttributeType=S --key-schema AttributeName=pk,KeyType=HASH \
     --billing-mode PAY_PER_REQUEST; then
  run required "chờ bảng ACTIVE" aws dynamodb wait table-exists --table-name "$ID"
  run required "ghi và đọc item" bash -c \
    "aws dynamodb put-item --table-name '$ID' --item '{\"pk\":{\"S\":\"a\"}}' && aws dynamodb get-item --table-name '$ID' --key '{\"pk\":{\"S\":\"a\"}}'"
  run required "xóa bảng" aws dynamodb delete-table --table-name "$ID"
fi

echo "[3] S3"
if [ "$REGION" = us-east-1 ]; then CB=(); else CB=(--create-bucket-configuration "LocationConstraint=$REGION"); fi
if run required "tạo bucket" aws s3api create-bucket --bucket "$BUCKET" ${CB[@]+"${CB[@]}"}; then
  run required "chặn truy cập công khai" aws s3api put-public-access-block --bucket "$BUCKET" \
    --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
  run required "ghi object" bash -c "echo test | aws s3 cp - 's3://${BUCKET}/t.txt'"
  run required "xóa object và bucket" bash -c "aws s3 rm 's3://${BUCKET}/t.txt' && aws s3api delete-bucket --bucket '$BUCKET'"
fi

echo "[4] SNS"
TOPIC_ARN=$(aws sns create-topic --name "$ID" --query TopicArn --output text 2>"$TMP/err")
if [ $? -eq 0 ]; then
  echo "  [PASS] tạo topic"; PASS=$((PASS+1))
  run required "publish message" aws sns publish --topic-arn "$TOPIC_ARN" --message "permcheck"
  run required "xóa topic" aws sns delete-topic --topic-arn "$TOPIC_ARN"
else
  echo "  [FAIL] tạo topic -> $(tail -1 "$TMP/err" | cut -c1-220)"; FAIL=$((FAIL+1))
fi

echo "[5] Lambda (gán LabRole)"
python3 -c "
import zipfile
z = zipfile.ZipFile('$TMP/f.zip', 'w')
z.writestr('index.py', 'def handler(event, context):\n    return {\"ok\": True}\n')
z.close()"
LAMBDA_OK=0
if run required "tạo function với LabRole (python3.12)" aws lambda create-function --function-name "$ID" \
     --runtime python3.12 --role "$ROLE_ARN" --handler index.handler --zip-file "fileb://$TMP/f.zip" --timeout 10; then
  LAMBDA_OK=1
  run required "chờ function Active" aws lambda wait function-active-v2 --function-name "$ID"
  run required "invoke function" aws lambda invoke --function-name "$ID" "$TMP/invoke.out"
fi

echo "[6] EventBridge Scheduled Rule (phương án chính)"
if [ $LAMBDA_OK -eq 1 ]; then
  FN_ARN=$(aws lambda get-function --function-name "$ID" --query Configuration.FunctionArn --output text 2>/dev/null)
  if run required "tạo rule rate(5 minutes), trạng thái DISABLED" aws events put-rule --name "$ID" \
       --schedule-expression "rate(5 minutes)" --state DISABLED; then
    RULE_ARN=$(aws events describe-rule --name "$ID" --query Arn --output text 2>/dev/null)
    run required "cấp quyền cho EventBridge gọi Lambda" aws lambda add-permission --function-name "$ID" \
      --statement-id eb --action lambda:InvokeFunction --principal events.amazonaws.com --source-arn "$RULE_ARN"
    run required "gắn Lambda làm target" aws events put-targets --rule "$ID" --targets "Id=1,Arn=$FN_ARN"
  fi
else
  echo "  [SKIP] cần Lambda tạo thành công ở bước 5"
fi

echo "[7] EventBridge Scheduler (phương án dự phòng, không bắt buộc)"
if [ $LAMBDA_OK -eq 1 ]; then
  run optional "tạo schedule dùng LabRole" aws scheduler create-schedule --name "$ID" \
    --schedule-expression "rate(5 minutes)" --flexible-time-window Mode=OFF --state DISABLED \
    --target "{\"Arn\":\"$FN_ARN\",\"RoleArn\":\"$ROLE_ARN\"}"
else
  echo "  [SKIP]"
fi

echo "[8] CloudWatch Logs"
run required "tạo và xóa log group" bash -c \
  "aws logs create-log-group --log-group-name '/aws/permcheck/$ID' && aws logs delete-log-group --log-group-name '/aws/permcheck/$ID'"

echo "[9] CloudFormation (cần cho IaC)"
cat > "$TMP/t.yaml" <<'YAML'
AWSTemplateFormatVersion: '2010-09-09'
Resources:
  T:
    Type: AWS::SNS::Topic
YAML
if run required "deploy stack thử (1 SNS topic)" aws cloudformation deploy --template-file "$TMP/t.yaml" --stack-name "$ID"; then
  run required "xóa stack" bash -c "aws cloudformation delete-stack --stack-name '$ID' && aws cloudformation wait stack-delete-complete --stack-name '$ID'"
fi

echo
echo "===== TỔNG KẾT: PASS=$PASS  FAIL=$FAIL  WARN=$WARN ====="
[ $FAIL -eq 0 ] && echo "Mọi mục bắt buộc đạt." || echo "Có mục bắt buộc thất bại: lưu nguyên file kết quả làm bằng chứng và xem hướng xử lý trong tài liệu."
[ $FAIL -eq 0 ]
exit $?