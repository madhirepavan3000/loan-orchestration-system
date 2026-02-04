# KreditBee Loan Disbursement & Repayment Orchestration System

**Production-grade microservice backend for fintech loan management.**

## 📋 Overview

A backend system that manages the complete loan lifecycle:
- **Loan Applications**: User eligibility verification, EMI calculation
- **Disbursement**: Async processing with idempotency
- **Repayment**: Payment processing with retry logic and exponential backoff
- **Notifications**: Event-driven email/SMS alerts
- **Reliability**: Structured logging, health checks, graceful error handling

---

## 🏗️ Architecture

### Microservices

| Service | Port | Purpose |
|---------|------|---------|
| **User Service** | 8001 | Registration, authentication, KYC |
| **Loan Service** | 8002 | Loan application, approval, lifecycle |
| **Payment Service** | 8003 | EMI processing, idempotency |
| **Notification Service** | 8004 | Event-driven notifications |
| **Worker Service** | N/A | Async disbursement & retry processing |

### Tech Stack

- **Framework**: FastAPI (Python)
- **Database**: PostgreSQL
- **Cache**: Redis
- **Containerization**: Docker, Docker Compose
- **Auth**: JWT
- **Async**: Python AsyncIO
- **Logging**: Structured JSON logging

---

## 🚀 Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.11+
- PostgreSQL 15+ (or use Docker)

### Local Development with Docker

```bash
# Clone repository
cd /path/to/kreditbee

# Start all services
docker-compose -f infra/docker-compose.yml up -d

# Verify services are healthy
curl http://localhost:8001/health
curl http://localhost:8002/health
curl http://localhost:8003/health
curl http://localhost:8004/health
```

### Without Docker

```bash
# 1. Start PostgreSQL and Redis
# Install locally or use cloud versions

# 2. Install dependencies for each service
cd services/user-service && pip install -r requirements.txt
cd services/loan-service && pip install -r requirements.txt
cd services/payment-service && pip install -r requirements.txt
cd services/notification-service && pip install -r requirements.txt
cd services/worker-service && pip install -r requirements.txt

# 3. Set environment variables
export DATABASE_URL=postgresql://user:password@localhost:5432/kreditbee
export JWT_SECRET=your-secret-key

# 4. Run each service
python services/user-service/main.py &
python services/loan-service/main.py &
python services/payment-service/main.py &
python services/notification-service/main.py &
python services/worker-service/main.py &
```

---

## 📡 API Endpoints

### User Service

```http
POST   /register
POST   /login
GET    /users/{user_id}
PUT    /users/{user_id}/kyc
```

### Loan Service

```http
POST   /loans/apply              # Apply for loan
POST   /loans/{id}/approve       # Approve loan (admin)
POST   /loans/{id}/disburse      # Disburse loan (worker)
GET    /loans/{id}               # Get loan details
GET    /loans/user/{user_id}     # Get user's loans
```

### Payment Service

```http
POST   /payments/repay           # Process EMI repayment (with idempotency)
GET    /payments/{id}            # Get payment status
GET    /payments/loan/{loan_id}  # Get loan payments
```

### Notification Service

```http
POST   /notifications/send                      # Generic notification
POST   /notifications/loan-approved             # Loan approval alert
POST   /notifications/disbursement-success      # Disbursement confirmation
POST   /notifications/payment-failed            # Payment failure alert
POST   /notifications/emi-due                   # EMI due reminder
GET    /notifications/{user_id}                 # Get user notifications
```

---

## 🔑 Key Features

### 1. **Idempotency** (Critical for Payment Safety)

Payment service prevents double-charging using idempotency keys:

```http
POST /payments/repay
Header: idempotency_key: user-123-emi-1-jan-2024

# Same request with same key = Same response
# Safe for retry on network failures
```

### 2. **Retry Logic with Exponential Backoff**

Worker service retries failed payments:
- Attempt 1: Immediate
- Attempt 2: After 1 hour
- Attempt 3: After 4 hours
- Attempt 4: After 24 hours
- Then: Mark loan as DEFAULTED

### 3. **Async Disbursement**

Worker service polls for approved loans and processes disbursement asynchronously:
- Reduces request latency
- Handles partial failures gracefully
- Sends notifications post-disbursement

### 4. **State Machine for Loans**

```
APPLIED → APPROVED → DISBURSED → ACTIVE → CLOSED
                          ↓
                      REJECTED
                          ↓
                      DEFAULTED
```

### 5. **Structured Logging**

All services log in JSON format for easy parsing:

```json
{
  "timestamp": "2024-02-04T10:30:45.123456",
  "level": "INFO",
  "service": "payment-service",
  "message": "Payment processed successfully",
  "payment_id": 42,
  "user_id": 10,
  "amount": 5000.00
}
```

---

## 🧪 Example Usage

### 1. Register User

```bash
curl -X POST http://localhost:8001/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "phone": "+919876543210",
    "password": "SecurePass123",
    "first_name": "John",
    "last_name": "Doe"
  }'
```

### 2. Update KYC

```bash
curl -X PUT http://localhost:8001/users/1/kyc \
  -H "Content-Type: application/json" \
  -d '{
    "annual_income": 500000,
    "credit_score": 720
  }'
```

### 3. Apply for Loan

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

### 4. Approve Loan

```bash
curl -X POST http://localhost:8002/loans/1/approve
```

### 5. Process EMI Payment (Idempotent)

```bash
curl -X POST http://localhost:8003/payments/repay \
  -H "Content-Type: application/json" \
  -H "idempotency_key: user-1-emi-1-feb-2024" \
  -d '{
    "loan_id": 1,
    "amount": 8789.67
  }'
```

---

## 🏗️ Project Structure

```
kreditbee/
├── services/
│   ├── user-service/           # User management & auth
│   ├── loan-service/           # Loan lifecycle
│   ├── payment-service/        # Payment processing
│   ├── notification-service/   # Event notifications
│   └── worker-service/         # Async orchestration
├── shared/
│   ├── models/                 # SQLAlchemy ORM models
│   ├── schemas/                # Pydantic request/response schemas
│   └── utils/                  # Config, DB, auth, logging, exceptions
├── infra/
│   ├── docker-compose.yml      # Local dev environment
│   └── postgres/               # Database initialization
├── .env.example                # Environment variables template
└── README.md                   # This file
```

---

## 📊 Database Schema

### Users Table
- `id`: Primary key
- `email`, `phone`: Unique identifiers
- `password_hash`: Hashed password
- `annual_income`, `credit_score`: KYC data
- `is_verified`: KYC verification status

### Loans Table
- `id`, `user_id`: Primary & foreign key
- `principal_amount`, `interest_rate`, `tenure_months`
- `emi_amount`: Calculated monthly payment
- `status`: State machine (APPLIED, APPROVED, DISBURSED, etc.)
- `disbursement_reference_id`: Unique disbursement identifier
- `emi_paid`: Number of EMIs paid so far

### Payments Table
- `id`, `loan_id`, `user_id`: Keys
- `amount`: Payment amount
- `emi_number`: Which EMI is this
- `status`: State (PENDING, PROCESSING, SUCCESS, FAILED, RETRY_SCHEDULED)
- `idempotency_key`: Unique payment identifier (CRITICAL)
- `gateway_reference_id`: Payment gateway transaction ID
- `retry_count`, `next_retry_at`: Retry scheduling

### Notifications Table
- `id`, `user_id`, `loan_id`, `payment_id`: Keys
- `type`: Notification type (LOAN_APPROVED, PAYMENT_FAILED, etc.)
- `status`: Delivery status (QUEUED, SENT, FAILED)
- `recipient_email`, `recipient_phone`: Delivery channels

---

## 🔐 Security Best Practices

✅ **Implemented:**
- Password hashing with bcrypt
- JWT tokens with expiration
- Input validation with Pydantic
- SQL injection prevention (ORM)
- Structured error messages (no sensitive data leaking)

⚠️ **Production TODO:**
- Enable HTTPS/TLS for all services
- Implement rate limiting
- Add request authentication middleware
- Rotate JWT secrets regularly
- Use AWS Secrets Manager for credentials
- Enable audit logging
- Implement RBAC (Role-Based Access Control)

---

## 🧪 Testing

### Unit Tests (To be added)

```bash
pytest tests/
```

### Integration Tests (To be added)

```bash
pytest tests/integration/
```

### Load Testing (To be added)

```bash
locust -f tests/load_test.py
```

---

## 📈 Performance Considerations

1. **Database Indexing**
   - Indexes on `user_id`, `status`, `created_at`
   - Composite index on `(loan_id, status)`

2. **Caching**
   - Redis for session tokens
   - Cache loan details for frequent lookups

3. **Connection Pooling**
   - SQLAlchemy pool_size=20, max_overflow=40

4. **Async Processing**
   - Disbursement processed in background (no user wait)
   - Payment retries don't block user operations

---

## 🚀 Deployment

### AWS Deployment

```bash
# Build and push Docker images to ECR
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <account-id>.dkr.ecr.us-east-1.amazonaws.com

docker build -t user-service services/user-service/
docker tag user-service:latest <account-id>.dkr.ecr.us-east-1.amazonaws.com/user-service:latest
docker push <account-id>.dkr.ecr.us-east-1.amazonaws.com/user-service:latest

# Deploy to ECS
# (Add CloudFormation/Terraform templates)
```

### Kubernetes Deployment

```bash
# Apply Kubernetes manifests (to be created)
kubectl apply -f k8s/
```

---

## 📝 Interview Talking Points

> "I built a microservice-based loan orchestration system focusing on **idempotency**, **retries**, and **failure handling**."

- ✅ **Idempotency**: Prevent double charges with idempotency keys
- ✅ **Retry Logic**: Exponential backoff for failed payments
- ✅ **Async Processing**: Worker service for non-blocking disbursement
- ✅ **State Machine**: Loan status transitions with validation
- ✅ **Observability**: Structured JSON logging for debugging
- ✅ **Reliability**: Graceful error handling, health checks
- ✅ **Scalability**: Microservices architecture, async workers
- ✅ **Database Design**: Proper indexing, foreign keys, constraints

---

## 📚 Learning Resources

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [SQLAlchemy ORM](https://docs.sqlalchemy.org/)
- [Docker Best Practices](https://docs.docker.com/develop/dev-best-practices/)
- [Fintech Backend Design](https://stripe.com/docs)

---

## 🤝 Contributing

1. Create feature branch: `git checkout -b feature/amazing-feature`
2. Commit changes: `git commit -m 'Add amazing feature'`
3. Push to branch: `git push origin feature/amazing-feature`
4. Open Pull Request

---

## 📄 License

Proprietary - KreditBee

---

## 👨‍💼 Author

Built as a portfolio project demonstrating backend engineering excellence.

**Questions?** Check service `main.py` files for detailed comments and inline documentation.
