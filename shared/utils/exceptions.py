"""Custom exceptions."""


class AppException(Exception):
    """Base application exception."""
    def __init__(self, message: str, error_code: str = "INTERNAL_ERROR", status_code: int = 500):
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        super().__init__(self.message)


class ValidationException(AppException):
    """Validation error."""
    def __init__(self, message: str):
        super().__init__(message, "VALIDATION_ERROR", 400)


class NotFoundException(AppException):
    """Resource not found."""
    def __init__(self, message: str):
        super().__init__(message, "NOT_FOUND", 404)


class UnauthorizedException(AppException):
    """Unauthorized access."""
    def __init__(self, message: str = "Unauthorized"):
        super().__init__(message, "UNAUTHORIZED", 401)


class IdempotencyException(AppException):
    """Idempotency key conflict."""
    def __init__(self, message: str):
        super().__init__(message, "IDEMPOTENCY_CONFLICT", 409)
