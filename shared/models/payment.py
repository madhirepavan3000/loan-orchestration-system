"""Payment transaction model."""
from sqlalchemy import Column, String, Float, Integer, ForeignKey, Enum as SQLEnum
from enum import Enum
from .base import BaseModel


class PaymentStatus(str, Enum):
    """Payment status states."""
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    RETRY_SCHEDULED = "RETRY_SCHEDULED"


class Payment(BaseModel):
    """Payment transaction model."""
    __tablename__ = "payments"

    loan_id = Column(Integer, ForeignKey("loans.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    # Payment details
    amount = Column(Float, nullable=False)
    emi_number = Column(Integer, nullable=False)
    
    # Status & retry tracking
    status = Column(SQLEnum(PaymentStatus), default=PaymentStatus.PENDING, index=True)
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    
    # Idempotency key for preventing duplicate payments
    idempotency_key = Column(String(100), unique=True, index=True, nullable=False)
    
    # Gateway reference
    gateway_reference_id = Column(String(100), nullable=True, unique=True)
    
    # Retry scheduling
    next_retry_at = Column(String(50), nullable=True)
    failure_reason = Column(String(500), nullable=True)
