"""Common schemas."""
from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class BaseResponse(BaseModel):
    """Base response schema."""
    success: bool
    message: str
    data: Optional[dict] = None
    
    class Config:
        from_attributes = True


class ErrorResponse(BaseModel):
    """Error response schema."""
    success: bool = False
    message: str
    error_code: str
    details: Optional[dict] = None
