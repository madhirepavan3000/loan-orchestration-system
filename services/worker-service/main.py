"""
Worker Service - Background job processing for disbursement and payment retries.

This is the async orchestration engine that:
1. Processes approved loans for disbursement (async)
2. Retries failed payments with exponential backoff
3. Handles state transitions and notifications
4. Ensures idempotency and reliability

ARCHITECTURE NOTES:
- Polls SQS queue (or runs on schedule)
- Implements exponential backoff for retries
- Maintains idempotency keys to prevent duplicates
- Updates multiple services via HTTP calls
- Handles failures gracefully with logging
"""

import asyncio
import httpx
import sys
import os
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

# Add shared module to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))

from shared.utils.db_local import SessionLocal, engine
from shared.utils.config import settings
from shared.utils.logging import get_logger
from shared.models.base import Base
from shared.models.loan import Loan, LoanStatus
from shared.models.payment import Payment, PaymentStatus

logger = get_logger("worker_service")

# Create tables on startup
Base.metadata.create_all(bind=engine)


# ====================== DISBURSEMENT WORKER ======================

async def process_loan_disbursement():
    """
    Process approved loans for disbursement.
    
    Flow:
    1. Find loans in APPROVED status
    2. Call loan service to update status to DISBURSED
    3. Send notification to user
    4. Update next EMI due date
    """
    db = SessionLocal()
    
    try:
        # Find pending disbursements
        pending_loans = db.query(Loan).filter(
            Loan.status == LoanStatus.APPROVED
        ).all()
        
        logger.info(
            f"Processing {len(pending_loans)} pending disbursements",
            service="worker-service",
            task="disbursement",
            count=len(pending_loans)
        )
        
        for loan in pending_loans:
            try:
                async with httpx.AsyncClient() as client:
                    # Call Loan Service to disburse
                    response = await client.post(
                        f"{settings.LOAN_SERVICE_URL}/loans/{loan.id}/disburse"
                    )
                    
                    if response.status_code == 200:
                        disbursement_data = response.json().get("data", {})
                        
                        # Notify user
                        notify_response = await client.post(
                            f"{settings.NOTIFICATION_SERVICE_URL}/notifications/disbursement-success",
                            json={
                                "user_id": loan.user_id,
                                "loan_id": loan.id,
                                "amount": loan.principal_amount,
                                "recipient_email": f"user_{loan.user_id}@kreditbee.com",  # Mock
                                "recipient_phone": f"+919876543210"  # Mock
                            }
                        )
                        
                        logger.info(
                            f"Loan disbursed: loan_id={loan.id}",
                            service="worker-service",
                            loan_id=loan.id,
                            disbursement_ref=disbursement_data.get("disbursement_reference_id")
                        )
                    else:
                        logger.error(
                            f"Disbursement failed for loan_id={loan.id}",
                            service="worker-service",
                            loan_id=loan.id,
                            status_code=response.status_code
                        )
            
            except Exception as e:
                logger.error(
                    f"Disbursement error for loan_id={loan.id}: {str(e)}",
                    service="worker-service",
                    loan_id=loan.id,
                    error=str(e)
                )
    
    finally:
        db.close()


# ====================== PAYMENT RETRY WORKER ======================

async def process_payment_retries():
    """
    Process failed payments for retry with exponential backoff.
    
    Logic:
    1. Find payments in FAILED status with retry_count < max_retries
    2. Check if retry_scheduled_at has passed
    3. Attempt retry using Payment Service
    4. Update retry count and next retry time if failed again
    5. If max retries exceeded, mark loan as DEFAULTED
    """
    db = SessionLocal()
    
    try:
        now = datetime.utcnow()
        
        # Find failed payments ready for retry
        failed_payments = db.query(Payment).filter(
            Payment.status == PaymentStatus.FAILED,
            Payment.retry_count < Payment.max_retries,
            Payment.next_retry_at <= now.isoformat()
        ).all()
        
        logger.info(
            f"Processing {len(failed_payments)} payment retries",
            service="worker-service",
            task="payment_retry",
            count=len(failed_payments)
        )
        
        for payment in failed_payments:
            try:
                loan = db.query(Loan).filter(Loan.id == payment.loan_id).first()
                
                if not loan:
                    logger.warning(
                        f"Loan not found for payment_id={payment.id}",
                        service="worker-service",
                        payment_id=payment.id
                    )
                    continue
                
                async with httpx.AsyncClient() as client:
                    # Retry payment
                    retry_response = await client.post(
                        f"{settings.PAYMENT_SERVICE_URL}/payments/repay",
                        json={
                            "loan_id": payment.loan_id,
                            "amount": payment.amount
                        },
                        headers={
                            "idempotency_key": payment.idempotency_key
                        }
                    )
                    
                    if retry_response.status_code == 200:
                        result = retry_response.json()
                        
                        if result.get("success"):
                            logger.info(
                                f"Payment retry successful: payment_id={payment.id}",
                                service="worker-service",
                                payment_id=payment.id,
                                attempt=payment.retry_count + 1
                            )
                        else:
                            # Retry failed again
                            payment.retry_count += 1
                            payment.status = PaymentStatus.RETRY_SCHEDULED
                            
                            # Exponential backoff: 1hr, 4hrs, 24hrs
                            backoff_hours = 2 ** payment.retry_count
                            payment.next_retry_at = (
                                now + timedelta(hours=backoff_hours)
                            ).isoformat()
                            
                            db.commit()
                            
                            if payment.retry_count >= payment.max_retries:
                                # Max retries exceeded - default loan
                                loan.status = LoanStatus.DEFAULTED
                                db.commit()
                                
                                logger.warning(
                                    f"Loan defaulted after max retries: loan_id={loan.id}",
                                    service="worker-service",
                                    loan_id=loan.id,
                                    payment_id=payment.id
                                )
                    else:
                        logger.error(
                            f"Payment retry API error: payment_id={payment.id}, status={retry_response.status_code}",
                            service="worker-service",
                            payment_id=payment.id
                        )
            
            except Exception as e:
                logger.error(
                    f"Payment retry error: payment_id={payment.id}, error={str(e)}",
                    service="worker-service",
                    payment_id=payment.id,
                    error=str(e)
                )
    
    finally:
        db.close()


# ====================== SCHEDULER ======================

async def scheduled_tasks():
    """Run periodic background tasks."""
    
    logger.info("Worker service started - running periodic tasks", service="worker-service")
    
    while True:
        try:
            # Run disbursement processing every 5 minutes
            await process_loan_disbursement()
            
            # Run payment retry processing every 2 minutes
            await process_payment_retries()
            
            # Sleep before next cycle
            await asyncio.sleep(120)  # 2 minutes
        
        except Exception as e:
            logger.error(
                f"Scheduler error: {str(e)}",
                service="worker-service",
                error=str(e)
            )
            await asyncio.sleep(60)  # Wait 1 minute before retry


# ====================== MAIN ======================

async def main():
    """Main entry point."""
    logger.info("Worker Service initializing...", service="worker-service")
    
    try:
        await scheduled_tasks()
    except KeyboardInterrupt:
        logger.info("Worker Service shutting down...", service="worker-service")


if __name__ == "__main__":
    asyncio.run(main())
