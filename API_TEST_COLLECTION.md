# KreditBee API Test Collection

This file contains all API calls for testing the system end-to-end.

## ========== USER SERVICE ==========

### 1. Register User
```bash
curl -X POST http://localhost:8001/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "john@example.com",
    "phone": "+919876543210",
    "password": "SecurePass123",
    "first_name": "John",
    "last_name": "Doe"
  }'
```
**Expected Response**: `user_id: 1`

---

### 2. Login User
```bash
curl -X POST http://localhost:8001/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "john@example.com",
    "password": "SecurePass123"
  }'
```
**Expected Response**: Contains `access_token` (JWT)

---

### 3. Get User Profile
```bash
curl -X GET http://localhost:8001/users/1
```
**Expected Response**: User details

---

### 4. Update KYC Information
```bash
curl -X PUT http://localhost:8001/users/1/kyc \
  -H "Content-Type: application/json" \
  -d '{
    "annual_income": 500000,
    "credit_score": 720
  }'
```
**Expected Response**: KYC updated, `is_verified: true`

---

## ========== LOAN SERVICE ==========

### 5. Apply for Loan
```bash
curl -X POST http://localhost:8002/loans/apply \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 1,
    "principal_amount": 100000,
    "tenure_months": 12,
    "interest_rate": 12.5
  }'
```
**Expected Response**: `loan_id: 1, status: APPLIED, emi_amount: 8789.67`

---

### 6. Get Loan Status
```bash
curl -X GET http://localhost:8002/loans/1
```
**Expected Response**: Complete loan details

---

### 7. Get User's Loans
```bash
curl -X GET http://localhost:8002/loans/user/1
```
**Expected Response**: Array of user's loans

---

### 8. Approve Loan (Admin Action)
```bash
curl -X POST http://localhost:8002/loans/1/approve
```
**Expected Response**: `status: APPROVED`

---

## ========== PAYMENT SERVICE ==========

### 9. Process EMI Payment (with Idempotency)
```bash
curl -X POST http://localhost:8003/payments/repay \
  -H "Content-Type: application/json" \
  -H "idempotency_key: user-1-emi-1-feb-2024" \
  -d '{
    "loan_id": 1,
    "amount": 8789.67
  }'
```
**Expected Response**: `status: SUCCESS` (or FAILED ~10% of time)

---

### 10. Retry Same Payment (Idempotency Test)
```bash
# Call this immediately after #9 with same idempotency_key
curl -X POST http://localhost:8003/payments/repay \
  -H "Content-Type: application/json" \
  -H "idempotency_key: user-1-emi-1-feb-2024" \
  -d '{
    "loan_id": 1,
    "amount": 8789.67
  }'
```
**Expected Response**: Exact same response as #9 (demonstrating idempotency)

---

### 11. Get Payment Status
```bash
curl -X GET http://localhost:8003/payments/1
```
**Expected Response**: Payment details

---

### 12. Get Loan's Payments
```bash
curl -X GET http://localhost:8003/payments/loan/1
```
**Expected Response**: All payments for this loan

---

## ========== NOTIFICATION SERVICE ==========

### 13. Get User Notifications
```bash
curl -X GET http://localhost:8004/notifications/1
```
**Expected Response**: List of notifications for user

---

### 14. Send Custom Notification
```bash
curl -X POST http://localhost:8004/notifications/send \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 1,
    "notification_type": "PAYMENT_SUCCESS",
    "title": "Payment Received",
    "message": "Your EMI payment has been received",
    "recipient_email": "john@example.com",
    "recipient_phone": "+919876543210",
    "loan_id": 1
  }'
```
**Expected Response**: Notification queued

---

## ========== HEALTH CHECKS ==========

### Health Check All Services
```bash
echo "User Service:"
curl -s http://localhost:8001/health | jq .

echo "Loan Service:"
curl -s http://localhost:8002/health | jq .

echo "Payment Service:"
curl -s http://localhost:8003/health | jq .

echo "Notification Service:"
curl -s http://localhost:8004/health | jq .
```

---

## ========== COMPLETE FLOW TEST ==========

Run these in sequence to test the entire system:

```bash
#!/bin/bash

echo "1. Register user..."
USER_RESPONSE=$(curl -s -X POST http://localhost:8001/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@example.com",
    "phone": "+919999999999",
    "password": "TestPass123",
    "first_name": "Test",
    "last_name": "User"
  }')
USER_ID=$(echo $USER_RESPONSE | jq -r '.data.user_id')
echo "User created: $USER_ID"

echo ""
echo "2. Update KYC..."
curl -s -X PUT http://localhost:8001/users/$USER_ID/kyc \
  -H "Content-Type: application/json" \
  -d '{
    "annual_income": 600000,
    "credit_score": 750
  }' | jq .

echo ""
echo "3. Apply for loan..."
LOAN_RESPONSE=$(curl -s -X POST http://localhost:8002/loans/apply \
  -H "Content-Type: application/json" \
  -d "{
    \"user_id\": $USER_ID,
    \"principal_amount\": 200000,
    \"tenure_months\": 24,
    \"interest_rate\": 10.5
  }")
LOAN_ID=$(echo $LOAN_RESPONSE | jq -r '.data.loan_id')
EMI=$(echo $LOAN_RESPONSE | jq -r '.data.emi_amount')
echo "Loan created: $LOAN_ID, EMI: $EMI"

echo ""
echo "4. Approve loan..."
curl -s -X POST http://localhost:8002/loans/$LOAN_ID/approve | jq .

echo ""
echo "5. Wait for auto-disbursement (5 seconds)..."
sleep 5

echo ""
echo "6. Check loan status..."
curl -s -X GET http://localhost:8002/loans/$LOAN_ID | jq .

echo ""
echo "7. Process EMI payment..."
curl -s -X POST http://localhost:8003/payments/repay \
  -H "Content-Type: application/json" \
  -H "idempotency_key: test-$USER_ID-emi-1" \
  -d "{
    \"loan_id\": $LOAN_ID,
    \"amount\": $EMI
  }" | jq .

echo ""
echo "8. Verify idempotency (same payment, same key)..."
curl -s -X POST http://localhost:8003/payments/repay \
  -H "Content-Type: application/json" \
  -H "idempotency_key: test-$USER_ID-emi-1" \
  -d "{
    \"loan_id\": $LOAN_ID,
    \"amount\": $EMI
  }" | jq .

echo ""
echo "✅ Full flow completed!"
```

Save this as `test_flow.sh` and run:
```bash
bash test_flow.sh
```

---

## ========== ADVANCED TEST CASES ==========

### Test 1: Double Charge Prevention (Idempotency)
```bash
# Same idempotency key should always return same result
for i in {1..5}; do
  echo "Attempt $i:"
  curl -s -X POST http://localhost:8003/payments/repay \
    -H "Content-Type: application/json" \
    -H "idempotency_key: same-key-12345" \
    -d '{"loan_id": 1, "amount": 8789.67}' | jq '.data.payment_id, .data.status'
  echo ""
done
```
**Expected**: All responses have same `payment_id`

---

### Test 2: Payment Retry (if failed)
```bash
# First attempt (might fail ~10%)
RESPONSE=$(curl -s -X POST http://localhost:8003/payments/repay \
  -H "Content-Type: application/json" \
  -H "idempotency_key: retry-test-1" \
  -d '{"loan_id": 1, "amount": 8789.67}')

STATUS=$(echo $RESPONSE | jq -r '.data.status')
echo "First attempt: $STATUS"

# If failed, wait and retry (worker should retry after 1 hour)
if [ "$STATUS" = "FAILED" ]; then
  echo "Payment failed. Worker will retry automatically."
fi
```

---

### Test 3: Loan State Transitions
```bash
# Try to approve already approved loan (should fail)
curl -X POST http://localhost:8002/loans/1/approve

# Expected error: "Loan cannot be approved from APPROVED status"
```

---

### Test 4: Invalid User KYC
```bash
# Try to apply for loan without KYC
curl -X POST http://localhost:8002/loans/apply \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 999,
    "principal_amount": 100000,
    "tenure_months": 12,
    "interest_rate": 12.5
  }'

# Expected error: "User not found"
```

---

### Test 5: Low Income Rejection
```bash
# Create user with low income
curl -X PUT http://localhost:8001/users/1/kyc \
  -H "Content-Type: application/json" \
  -d '{
    "annual_income": 50000,
    "credit_score": 800
  }'

# Try to apply for large loan (should be rejected)
curl -X POST http://localhost:8002/loans/apply \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 1,
    "principal_amount": 1000000,
    "tenure_months": 12,
    "interest_rate": 12.5
  }'

# Expected: Loan status = REJECTED, rejection_reason contains income message
```

---

## ========== MONITORING & DEBUGGING ==========

### Check Service Logs
```bash
# User Service logs
docker logs user_service -f

# Loan Service logs
docker logs loan_service -f

# Payment Service logs
docker logs payment_service -f

# Worker Service logs
docker logs worker_service -f
```

---

### Check Database State
```bash
# Connect to PostgreSQL
docker exec -it kreditbee_db psql -U kreditbee -d kreditbee

# Then in psql:
SELECT * FROM users;
SELECT * FROM loans;
SELECT * FROM payments;
SELECT * FROM notifications;
```

---

### View All API Responses Pretty
```bash
# Install jq if not installed
# macOS: brew install jq
# Linux: apt-get install jq

# Then use | jq to pretty-print any response:
curl -s http://localhost:8001/health | jq .
```

---

## ========== POSTMAN COLLECTION ==========

Import this JSON into Postman to test all endpoints:

```json
{
  "info": {
    "name": "KreditBee API",
    "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
  },
  "item": [
    {
      "name": "User Service",
      "item": [
        {
          "name": "Register",
          "request": {
            "method": "POST",
            "url": "http://localhost:8001/register",
            "header": [{"key": "Content-Type", "value": "application/json"}],
            "body": {
              "raw": "{\"email\":\"user@test.com\",\"phone\":\"+919999999999\",\"password\":\"Pass123\",\"first_name\":\"John\",\"last_name\":\"Doe\"}"
            }
          }
        }
      ]
    }
  ]
}
```

---

**💡 Tips:**
- Use `| jq` to pretty-print JSON responses
- Save idempotency_key values for testing retries
- Check worker logs to see async processing in action
- Database queries show real state changes
