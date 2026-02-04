"""User Service - User registration, authentication, and profile management."""
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from passlib.context import CryptContext
from datetime import timedelta
import sys
import os

# Add shared module to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))

from shared.utils.db_local import get_db, engine
from shared.utils.config import settings
from shared.utils.auth import create_access_token
from shared.utils.exceptions import ValidationException, NotFoundException
from shared.utils.logging import get_logger
from shared.models.base import Base
from shared.models.user import User

app = FastAPI(title="User Service", version="1.0.0")
logger = get_logger("user_service")

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Create tables on startup
Base.metadata.create_all(bind=engine)


@app.on_event("startup")
async def startup_event():
    """Initialize service."""
    logger.info("User Service starting...", service="user-service")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    logger.info("User Service shutting down...", service="user-service")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "user-service"}


# ====================== SCHEMAS ======================

class UserRegisterRequest:
    """User registration request."""
    def __init__(self, email: str, phone: str, password: str, first_name: str, last_name: str):
        self.email = email
        self.phone = phone
        self.password = password
        self.first_name = first_name
        self.last_name = last_name


class UserLoginRequest:
    """User login request."""
    def __init__(self, email: str, password: str):
        self.email = email
        self.password = password


# ====================== HELPERS ======================

def hash_password(password: str) -> str:
    """Hash password."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password."""
    return pwd_context.verify(plain_password, hashed_password)


# ====================== ENDPOINTS ======================

@app.post("/register")
async def register_user(
    email: str,
    phone: str,
    password: str,
    first_name: str,
    last_name: str,
    db: Session = Depends(get_db)
):
    """Register a new user."""
    logger.info(f"User registration attempt: {email}", service="user-service")
    
    # Check if user exists
    existing_user = db.query(User).filter(
        (User.email == email) | (User.phone == phone)
    ).first()
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with this email or phone already exists"
        )
    
    # Create new user
    hashed_password = hash_password(password)
    new_user = User(
        email=email,
        phone=phone,
        password_hash=hashed_password,
        first_name=first_name,
        last_name=last_name
    )
    
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    logger.info(f"User registered successfully: {email}", service="user-service", user_id=new_user.id)
    
    return {
        "success": True,
        "message": "User registered successfully",
        "data": {
            "user_id": new_user.id,
            "email": new_user.email,
            "phone": new_user.phone,
            "first_name": new_user.first_name,
            "last_name": new_user.last_name
        }
    }


@app.post("/login")
async def login_user(
    email: str,
    password: str,
    db: Session = Depends(get_db)
):
    """Login user and return JWT token."""
    logger.info(f"User login attempt: {email}", service="user-service")
    
    user = db.query(User).filter(User.email == email).first()
    
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    # Create access token
    access_token = create_access_token(
        data={"sub": user.id, "email": user.email}
    )
    
    logger.info(f"User logged in successfully: {email}", service="user-service", user_id=user.id)
    
    return {
        "success": True,
        "message": "Login successful",
        "data": {
            "access_token": access_token,
            "token_type": "bearer",
            "user_id": user.id,
            "email": user.email
        }
    }


@app.get("/users/{user_id}")
async def get_user(
    user_id: int,
    db: Session = Depends(get_db)
):
    """Get user profile by ID."""
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return {
        "success": True,
        "data": {
            "id": user.id,
            "email": user.email,
            "phone": user.phone,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "annual_income": user.annual_income,
            "credit_score": user.credit_score,
            "is_active": user.is_active,
            "is_verified": user.is_verified,
            "created_at": user.created_at.isoformat()
        }
    }


@app.put("/users/{user_id}/kyc")
async def update_kyc(
    user_id: int,
    annual_income: float,
    credit_score: int,
    db: Session = Depends(get_db)
):
    """Update user KYC information."""
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    user.annual_income = annual_income
    user.credit_score = credit_score
    user.is_verified = True
    
    db.commit()
    db.refresh(user)
    
    logger.info(f"KYC updated for user: {user_id}", service="user-service", user_id=user_id)
    
    return {
        "success": True,
        "message": "KYC information updated",
        "data": {
            "user_id": user.id,
            "annual_income": user.annual_income,
            "credit_score": user.credit_score,
            "is_verified": user.is_verified
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
