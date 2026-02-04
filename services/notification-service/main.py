"""Notification Service - Event-driven notification delivery."""
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime
import sys
import os

# Add shared module to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))

from shared.utils.db_local import get_db, engine
from shared.utils.config import settings
from shared.utils.logging import get_logger
from shared.models.base import Base
from shared.models.notification import Notification, NotificationType, NotificationStatus

app = FastAPI(title="Notification Service", version="1.0.0")
logger = get_logger("notification_service")

# Create tables on startup
Base.metadata.create_all(bind=engine)


@app.on_event("startup")
async def startup_event():
    """Initialize service."""
    logger.info("Notification Service starting...", service="notification-service")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    logger.info("Notification Service shutting down...", service="notification-service")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "notification-service"}


# ====================== MOCKED NOTIFICATION CHANNELS ======================

def send_email(recipient: str, title: str, message: str) -> bool:
    """Mock email sending."""
    logger.info(
        f"Email sent: {recipient}",
        service="notification-service",
        channel="email",
        recipient=recipient
    )
    return True


def send_sms(recipient: str, message: str) -> bool:
    """Mock SMS sending."""
    logger.info(
        f"SMS sent: {recipient}",
        service="notification-service",
        channel="sms",
        recipient=recipient
    )
    return True


# ====================== ENDPOINTS ======================

@app.post("/notifications/send")
async def send_notification(
    user_id: int,
    notification_type: str,
    title: str,
    message: str,
    recipient_email: str = None,
    recipient_phone: str = None,
    loan_id: int = None,
    payment_id: int = None,
    db: Session = Depends(get_db)
):
    """
    Send notification to user via email/SMS.
    
    This is an internal endpoint called by other services
    when events occur (loan approved, payment failed, etc).
    """
    
    logger.info(
        f"Sending notification: type={notification_type}, user_id={user_id}",
        service="notification-service",
        user_id=user_id,
        notification_type=notification_type
    )
    
    # Create notification record
    notification = Notification(
        user_id=user_id,
        loan_id=loan_id,
        payment_id=payment_id,
        type=NotificationType(notification_type),
        title=title,
        message=message,
        recipient_email=recipient_email,
        recipient_phone=recipient_phone,
        status=NotificationStatus.QUEUED
    )
    
    db.add(notification)
    db.commit()
    db.refresh(notification)
    
    # Attempt to send notification
    notification.status = NotificationStatus.SENT
    
    try:
        # Send via email if provided
        if recipient_email:
            email_sent = send_email(recipient_email, title, message)
            if not email_sent:
                notification.status = NotificationStatus.FAILED
                notification.last_error = "Email delivery failed"
        
        # Send via SMS if provided
        if recipient_phone:
            sms_sent = send_sms(recipient_phone, message)
            if not sms_sent:
                notification.status = NotificationStatus.FAILED
                notification.last_error = "SMS delivery failed"
        
        db.commit()
        db.refresh(notification)
        
        logger.info(
            f"Notification sent: notification_id={notification.id}",
            service="notification-service",
            notification_id=notification.id,
            status=notification.status
        )
        
        return {
            "success": True,
            "message": "Notification queued for delivery",
            "data": {
                "notification_id": notification.id,
                "status": notification.status,
                "type": notification.type
            }
        }
    
    except Exception as e:
        notification.status = NotificationStatus.FAILED
        notification.last_error = str(e)
        db.commit()
        
        logger.error(
            f"Notification delivery failed: {str(e)}",
            service="notification-service",
            error=str(e),
            notification_id=notification.id
        )
        
        raise HTTPException(status_code=500, detail="Failed to send notification")


@app.post("/notifications/loan-approved")
async def notify_loan_approved(
    user_id: int,
    loan_id: int,
    recipient_email: str,
    recipient_phone: str,
    db: Session = Depends(get_db)
):
    """Notify user of loan approval."""
    return await send_notification(
        user_id=user_id,
        notification_type=NotificationType.LOAN_APPROVED.value,
        title="Loan Approved",
        message=f"Congratulations! Your loan application (ID: {loan_id}) has been approved.",
        recipient_email=recipient_email,
        recipient_phone=recipient_phone,
        loan_id=loan_id,
        db=db
    )


@app.post("/notifications/disbursement-success")
async def notify_disbursement_success(
    user_id: int,
    loan_id: int,
    amount: float,
    recipient_email: str,
    recipient_phone: str,
    db: Session = Depends(get_db)
):
    """Notify user of disbursement."""
    return await send_notification(
        user_id=user_id,
        notification_type=NotificationType.DISBURSEMENT_SUCCESS.value,
        title="Loan Disbursed",
        message=f"Your loan of ₹{amount} has been successfully disbursed to your account.",
        recipient_email=recipient_email,
        recipient_phone=recipient_phone,
        loan_id=loan_id,
        db=db
    )


@app.post("/notifications/payment-failed")
async def notify_payment_failed(
    user_id: int,
    loan_id: int,
    payment_id: int,
    recipient_email: str,
    recipient_phone: str,
    db: Session = Depends(get_db)
):
    """Notify user of payment failure."""
    return await send_notification(
        user_id=user_id,
        notification_type=NotificationType.PAYMENT_FAILED.value,
        title="Payment Failed",
        message=f"Your EMI payment failed. Please retry your payment. We will auto-retry in 24 hours.",
        recipient_email=recipient_email,
        recipient_phone=recipient_phone,
        loan_id=loan_id,
        payment_id=payment_id,
        db=db
    )


@app.post("/notifications/emi-due")
async def notify_emi_due(
    user_id: int,
    loan_id: int,
    amount: float,
    due_date: str,
    recipient_email: str,
    recipient_phone: str,
    db: Session = Depends(get_db)
):
    """Notify user of EMI due."""
    return await send_notification(
        user_id=user_id,
        notification_type=NotificationType.EMI_DUE_REMINDER.value,
        title="EMI Payment Due",
        message=f"Your EMI of ₹{amount} is due on {due_date}. Please make payment on time.",
        recipient_email=recipient_email,
        recipient_phone=recipient_phone,
        loan_id=loan_id,
        db=db
    )


@app.get("/notifications/{user_id}")
async def get_user_notifications(
    user_id: int,
    db: Session = Depends(get_db)
):
    """Get all notifications for a user."""
    notifications = db.query(Notification).filter(
        Notification.user_id == user_id
    ).order_by(Notification.created_at.desc()).all()
    
    return {
        "success": True,
        "data": [
            {
                "notification_id": n.id,
                "type": n.type,
                "title": n.title,
                "status": n.status,
                "created_at": n.created_at.isoformat()
            }
            for n in notifications
        ],
        "count": len(notifications)
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8004)
