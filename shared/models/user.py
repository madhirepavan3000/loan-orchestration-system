"""User database model."""
from sqlalchemy import Column, String, Float, Boolean, Integer
from .base import BaseModel


class User(BaseModel):
    """User model for authentication and profile."""
    __tablename__ = "users"

    email = Column(String(255), unique=True, index=True, nullable=False)
    phone = Column(String(20), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    
    # KYC & Risk
    annual_income = Column(Float, nullable=True)
    credit_score = Column(Integer, nullable=True)  # Mocked: 300-900
    
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
