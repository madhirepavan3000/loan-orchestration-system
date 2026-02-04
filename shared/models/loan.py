"""Loan database model."""
from sqlalchemy import Column, String, Float, Integer, ForeignKey, Enum as SQLEnum
from enum import Enum
from .base import BaseModel


class LoanStatus(str, Enum):
    """Loan status states."""
    APPLIED = "APPLIED"
    APPROVED = "APPROVED"
    DISBURSED = "DISBURSED"
    ACTIVE = "ACTIVE"
    CLOSED = "CLOSED"
    DEFAULTED = "DEFAULTED"
    REJECTED = "REJECTED"


class Loan(BaseModel):
    """Loan model."""
    __tablename__ = "loans"

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    # Loan details
    principal_amount = Column(Float, nullable=False)
    interest_rate = Column(Float, nullable=False)  # percentage per annum
    tenure_months = Column(Integer, nullable=False)
    emi_amount = Column(Float, nullable=False)
    
    # Status tracking
    status = Column(SQLEnum(LoanStatus), default=LoanStatus.APPLIED, index=True)
    
    # Disbursement tracking
    disbursement_date = Column(String(50), nullable=True)
    disbursement_reference_id = Column(String(100), unique=True, nullable=True)
    
    # Payment tracking
    emi_paid = Column(Integer, default=0)  # number of EMIs paid
    next_emi_due_date = Column(String(50), nullable=True)
    
    # Metadata
    rejection_reason = Column(String(500), nullable=True)
    remarks = Column(String(500), nullable=True)
