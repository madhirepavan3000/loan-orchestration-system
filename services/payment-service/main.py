"""Payment Service - Loan repayment processing with idempotency and retry logic."""
from fastapi import FastAPI, Depends, HTTPException, status, Header
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import sys
import os
import uuid

# Add shared module to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))

from shared.utils.db_local import get_db, engine
from shared.utils.config import settings
from shared.utils.logging import get_logger
from shared.utils.exceptions import IdempotencyException
from shared.models.base import Base
from shared.models.payment import Payment, PaymentStatus
from shared.models.loan import Loan, LoanStatus

app = FastAPI(title="Payment Service", version="1.0.0")
logger = get_logger("payment_service")

# Create tables on startup
Base.metadata.create_all(bind=engine)


@app.on_event("startup")
async def startup_event():
    """Initialize service."""
    logger.info("Payment Service starting...", service="payment-service")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    logger.info("Payment Service shutting down...", service="payment-service")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "payment-service"}


# ====================== HELPERS ======================

def mock_payment_gateway_call(amount: float, gateway_ref: str) -> bool:
    """
    Mock payment gateway call.
    In production, this would call Razorpay, Stripe, etc.
    
    Returns True 90% of the time (simulating real-world failure rate).
    """
    import random
    return random.random() < 0.9


# ====================== ENDPOINTS ======================

@app.post("/payments/repay")
async def process_payment(
    loan_id: int,
    amount: float,
    idempotency_key: str = Header(None),
    db: Session = Depends(get_db)
):
    """
    Process EMI repayment with idempotency.
    
    Args:
        loan_id: Loan ID
        amount: Payment amount
        idempotency_key: Unique key for idempotency (prevents duplicate payments)
    
    Returns:
        Payment result with transaction reference
    
    IMPORTANT INTERVIEW CONCEPT:
    - Idempotency prevents double charging
    - Same idempotency_key returns same result even if called multiple times
    - Used for handling network retries safely
    """
    
    if not idempotency_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="idempotency_key header is required"
        )
    
    logger.info(
        f"Payment request: loan_id={loan_id}, amount={amount}, idempotency_key={idempotency_key}",
        service="payment-service",
        loan_id=loan_id
    )
    
    # Check if payment with this idempotency key already exists
    existing_payment = db.query(Payment).filter(
        Payment.idempotency_key == idempotency_key
    ).first()
    
    if existing_payment:
        logger.info(
            f"Idempotent payment detected: {idempotency_key}",
            service="payment-service",
            payment_id=existing_payment.id
        )
        
        return {
            "success": existing_payment.status == PaymentStatus.SUCCESS,
            "message": "Payment processed (idempotent)",
            "data": {
                "payment_id": existing_payment.id,
                "status": existing_payment.status,
                "gateway_reference_id": existing_payment.gateway_reference_id,
                "note": "This is a cached response from previous request"
            }
        }
    
    # Verify loan exists
    loan = db.query(Loan).filter(Loan.id == loan_id).first()
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
    
    if loan.status not in [LoanStatus.DISBURSED, LoanStatus.ACTIVE]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot process payment for loan in {loan.status} status"
        )
    
    # Validate EMI amount
    if abs(amount - loan.emi_amount) > 0.01:  # Allow small rounding differences
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid payment amount. Expected {loan.emi_amount}, got {amount}"
        )
    
    # Generate gateway reference ID
    gateway_ref = f"PAY-{uuid.uuid4().hex[:12].upper()}"
    
    # Create payment record (initially PENDING)
    payment = Payment(
        loan_id=loan_id,
        user_id=loan.user_id,
        amount=amount,
        emi_number=loan.emi_paid + 1,
        status=PaymentStatus.PENDING,
        idempotency_key=idempotency_key,
        gateway_reference_id=gateway_ref
    )
    
    db.add(payment)
    db.commit()
    db.refresh(payment)
    
    logger.info(
        f"Payment record created: payment_id={payment.id}, status={payment.status}",
        service="payment-service",
        payment_id=payment.id,
        loan_id=loan_id
    )
    
    # Call mock payment gateway
    payment.status = PaymentStatus.PROCESSING
    db.commit()
    
    try:
        success = mock_payment_gateway_call(amount, gateway_ref)
        
        if success:
            # Payment successful
            payment.status = PaymentStatus.SUCCESS
            loan.emi_paid += 1
            
            # Update next EMI due date
            if loan.emi_paid < loan.tenure_months:
                loan.next_emi_due_date = (
                    datetime.utcnow() + timedelta(days=30)
                ).date().isoformat()
            else:
                # All EMIs paid
                loan.status = LoanStatus.CLOSED
                loan.next_emi_due_date = None
            
            db.commit()
            db.refresh(payment)
            
            logger.info(
                f"Payment successful: payment_id={payment.id}",
                service="payment-service",
                payment_id=payment.id,
                loan_id=loan_id
            )
            
            return {
                "success": True,
                "message": "Payment processed successfully",
                "data": {
                    "payment_id": payment.id,
                    "status": payment.status,
                    "amount": payment.amount,
                    "gateway_reference_id": gateway_ref,
                    "emi_number": payment.emi_number,
                    "loan_status": loan.status
                }
            }
        else:
            # Payment failed - mark for retry
            payment.status = PaymentStatus.FAILED
            payment.failure_reason = "Payment gateway declined"
            payment.next_retry_at = (
                datetime.utcnow() + timedelta(hours=1)
            ).isoformat()
            
            db.commit()
            db.refresh(payment)
            
            logger.warning(
                f"Payment failed: payment_id={payment.id}",
                service="payment-service",
                payment_id=payment.id,
                loan_id=loan_id
            )
            
            return {
                "success": False,
                "message": "Payment failed",
                "data": {
                    "payment_id": payment.id,
                    "status": payment.status,
                    "failure_reason": payment.failure_reason,
                    "retry_scheduled_at": payment.next_retry_at,
                    "retry_count": payment.retry_count
                }
            }
    
    except Exception as e:
        payment.status = PaymentStatus.FAILED
        payment.failure_reason = str(e)
        db.commit()
        
        logger.error(
            f"Payment processing error: {str(e)}",
            service="payment-service",
            payment_id=payment.id,
            error=str(e)
        )
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Payment processing failed"
        )


@app.get("/payments/{payment_id}")
async def get_payment_status(
    payment_id: int,
    db: Session = Depends(get_db)
):
    """Get payment status and details."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    
    return {
        "success": True,
        "data": {
            "payment_id": payment.id,
            "loan_id": payment.loan_id,
            "amount": payment.amount,
            "emi_number": payment.emi_number,
            "status": payment.status,
            "retry_count": payment.retry_count,
            "gateway_reference_id": payment.gateway_reference_id,
            "failure_reason": payment.failure_reason,
            "created_at": payment.created_at.isoformat()
        }
    }


@app.get("/payments/loan/{loan_id}")
async def get_loan_payments(
    loan_id: int,
    db: Session = Depends(get_db)
):
    """Get all payments for a loan."""
    payments = db.query(Payment).filter(Payment.loan_id == loan_id).all()
    
    return {
        "success": True,
        "data": [
            {
                "payment_id": p.id,
                "emi_number": p.emi_number,
                "amount": p.amount,
                "status": p.status,
                "created_at": p.created_at.isoformat()
            }
            for p in payments
        ],
        "count": len(payments)
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8003)
