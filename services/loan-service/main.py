"""Loan Service - Loan application, approval, and lifecycle management."""
from fastapi import FastAPI, Depends, HTTPException, status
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
from shared.models.base import Base
from shared.models.loan import Loan, LoanStatus
from shared.models.user import User

app = FastAPI(title="Loan Service", version="1.0.0")
logger = get_logger("loan_service")

# Create tables on startup
Base.metadata.create_all(bind=engine)


@app.on_event("startup")
async def startup_event():
    """Initialize service."""
    logger.info("Loan Service starting...", service="loan-service")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    logger.info("Loan Service shutting down...", service="loan-service")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "loan-service"}


# ====================== HELPERS ======================

def calculate_emi(principal: float, annual_rate: float, months: int) -> float:
    """Calculate EMI (Equated Monthly Installment)."""
    monthly_rate = annual_rate / 100 / 12
    if monthly_rate == 0:
        return principal / months
    
    emi = (principal * monthly_rate * (1 + monthly_rate) ** months) / ((1 + monthly_rate) ** months - 1)
    return round(emi, 2)


def check_eligibility(annual_income: float, credit_score: int, principal_amount: float) -> tuple[bool, str]:
    """Check loan eligibility."""
    
    # Mocked eligibility rules
    MIN_INCOME = 200000
    MIN_CREDIT_SCORE = 650
    MAX_LTV = 0.8  # Loan-to-value ratio
    
    if annual_income < MIN_INCOME:
        return False, f"Annual income must be at least {MIN_INCOME}"
    
    if credit_score < MIN_CREDIT_SCORE:
        return False, f"Credit score must be at least {MIN_CREDIT_SCORE}"
    
    max_loan = annual_income * MAX_LTV
    if principal_amount > max_loan:
        return False, f"Loan amount exceeds maximum allowed: {max_loan}"
    
    return True, "Eligible"


# ====================== ENDPOINTS ======================

@app.post("/loans/apply")
async def apply_for_loan(
    user_id: int,
    principal_amount: float,
    tenure_months: int,
    interest_rate: float,
    db: Session = Depends(get_db)
):
    """Apply for a new loan."""
    logger.info(
        f"Loan application: user_id={user_id}, amount={principal_amount}",
        service="loan-service",
        user_id=user_id
    )
    
    # Verify user exists
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Check KYC verification
    if not user.is_verified or user.credit_score is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User must complete KYC before applying for loan"
        )
    
    # Check eligibility
    is_eligible, message = check_eligibility(user.annual_income, user.credit_score, principal_amount)
    
    if not is_eligible:
        # Create rejected loan
        loan = Loan(
            user_id=user_id,
            principal_amount=principal_amount,
            interest_rate=interest_rate,
            tenure_months=tenure_months,
            emi_amount=0,
            status=LoanStatus.REJECTED,
            rejection_reason=message
        )
        db.add(loan)
        db.commit()
        db.refresh(loan)
        
        logger.info(
            f"Loan rejected: {message}",
            service="loan-service",
            user_id=user_id,
            loan_id=loan.id
        )
        
        return {
            "success": False,
            "message": "Loan application rejected",
            "data": {
                "loan_id": loan.id,
                "status": loan.status,
                "reason": loan.rejection_reason
            }
        }
    
    # Calculate EMI
    emi = calculate_emi(principal_amount, interest_rate, tenure_months)
    
    # Create loan application
    loan = Loan(
        user_id=user_id,
        principal_amount=principal_amount,
        interest_rate=interest_rate,
        tenure_months=tenure_months,
        emi_amount=emi,
        status=LoanStatus.APPLIED
    )
    
    db.add(loan)
    db.commit()
    db.refresh(loan)
    
    logger.info(
        f"Loan application created: loan_id={loan.id}",
        service="loan-service",
        user_id=user_id,
        loan_id=loan.id
    )
    
    return {
        "success": True,
        "message": "Loan application submitted",
        "data": {
            "loan_id": loan.id,
            "user_id": loan.user_id,
            "principal_amount": loan.principal_amount,
            "interest_rate": loan.interest_rate,
            "tenure_months": loan.tenure_months,
            "emi_amount": loan.emi_amount,
            "status": loan.status,
            "created_at": loan.created_at.isoformat()
        }
    }


@app.post("/loans/{loan_id}/approve")
async def approve_loan(
    loan_id: int,
    db: Session = Depends(get_db)
):
    """Approve a loan application."""
    loan = db.query(Loan).filter(Loan.id == loan_id).first()
    
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
    
    if loan.status != LoanStatus.APPLIED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Loan cannot be approved from {loan.status} status"
        )
    
    loan.status = LoanStatus.APPROVED
    db.commit()
    db.refresh(loan)
    
    logger.info(
        f"Loan approved: loan_id={loan_id}",
        service="loan-service",
        loan_id=loan_id,
        user_id=loan.user_id
    )
    
    return {
        "success": True,
        "message": "Loan approved successfully",
        "data": {
            "loan_id": loan.id,
            "status": loan.status,
            "next_step": "Awaiting disbursement"
        }
    }


@app.post("/loans/{loan_id}/disburse")
async def disburse_loan(
    loan_id: int,
    db: Session = Depends(get_db)
):
    """Mark loan as disbursed (called by worker service)."""
    loan = db.query(Loan).filter(Loan.id == loan_id).first()
    
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
    
    if loan.status != LoanStatus.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Loan must be in APPROVED status"
        )
    
    # Generate disbursement reference
    disbursement_ref = f"DISB-{uuid.uuid4().hex[:12].upper()}"
    
    loan.status = LoanStatus.DISBURSED
    loan.disbursement_date = datetime.utcnow().isoformat()
    loan.disbursement_reference_id = disbursement_ref
    loan.next_emi_due_date = (datetime.utcnow() + timedelta(days=30)).date().isoformat()
    
    db.commit()
    db.refresh(loan)
    
    logger.info(
        f"Loan disbursed: loan_id={loan_id}, ref={disbursement_ref}",
        service="loan-service",
        loan_id=loan_id
    )
    
    return {
        "success": True,
        "message": "Loan disbursed successfully",
        "data": {
            "loan_id": loan.id,
            "status": loan.status,
            "disbursement_reference_id": disbursement_ref,
            "disbursement_date": loan.disbursement_date,
            "next_emi_due_date": loan.next_emi_due_date
        }
    }


@app.get("/loans/{loan_id}")
async def get_loan_status(
    loan_id: int,
    db: Session = Depends(get_db)
):
    """Get loan details and status."""
    loan = db.query(Loan).filter(Loan.id == loan_id).first()
    
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
    
    return {
        "success": True,
        "data": {
            "loan_id": loan.id,
            "user_id": loan.user_id,
            "principal_amount": loan.principal_amount,
            "interest_rate": loan.interest_rate,
            "tenure_months": loan.tenure_months,
            "emi_amount": loan.emi_amount,
            "status": loan.status,
            "emi_paid": loan.emi_paid,
            "next_emi_due_date": loan.next_emi_due_date,
            "disbursement_reference_id": loan.disbursement_reference_id,
            "created_at": loan.created_at.isoformat()
        }
    }


@app.get("/loans/user/{user_id}")
async def get_user_loans(
    user_id: int,
    db: Session = Depends(get_db)
):
    """Get all loans for a user."""
    loans = db.query(Loan).filter(Loan.user_id == user_id).all()
    
    return {
        "success": True,
        "data": [
            {
                "loan_id": loan.id,
                "principal_amount": loan.principal_amount,
                "status": loan.status,
                "emi_amount": loan.emi_amount,
                "emi_paid": loan.emi_paid,
                "created_at": loan.created_at.isoformat()
            }
            for loan in loans
        ],
        "count": len(loans)
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
