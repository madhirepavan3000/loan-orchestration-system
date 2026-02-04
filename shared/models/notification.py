"""Notification event model."""
from sqlalchemy import Column, String, Integer, ForeignKey, Enum as SQLEnum, Boolean, Text
from enum import Enum
from .base import BaseModel


class NotificationType(str, Enum):
    """Notification types."""
    LOAN_APPROVED = "LOAN_APPROVED"
    LOAN_REJECTED = "LOAN_REJECTED"
    DISBURSEMENT_SUCCESS = "DISBURSEMENT_SUCCESS"
    DISBURSEMENT_FAILED = "DISBURSEMENT_FAILED"
    EMI_DUE_REMINDER = "EMI_DUE_REMINDER"
    PAYMENT_SUCCESS = "PAYMENT_SUCCESS"
    PAYMENT_FAILED = "PAYMENT_FAILED"
    PAYMENT_OVERDUE = "PAYMENT_OVERDUE"
    LOAN_CLOSED = "LOAN_CLOSED"
    LOAN_DEFAULTED = "LOAN_DEFAULTED"


class NotificationStatus(str, Enum):
    """Notification delivery status."""
    QUEUED = "QUEUED"
    SENT = "SENT"
    FAILED = "FAILED"
    RETRYING = "RETRYING"


class Notification(BaseModel):
    """Notification event log."""
    __tablename__ = "notifications"

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    loan_id = Column(Integer, ForeignKey("loans.id"), nullable=True)
    payment_id = Column(Integer, ForeignKey("payments.id"), nullable=True)
    
    # Notification details
    type = Column(SQLEnum(NotificationType), nullable=False, index=True)
    status = Column(SQLEnum(NotificationStatus), default=NotificationStatus.QUEUED, index=True)
    
    # Content
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    
    # Delivery info
    recipient_email = Column(String(255), nullable=True)
    recipient_phone = Column(String(20), nullable=True)
    
    # Retry tracking
    retry_count = Column(Integer, default=0)
    last_error = Column(Text, nullable=True)
