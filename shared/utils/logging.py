"""Structured logging setup."""
import logging
import json
from datetime import datetime
from .config import settings


class StructuredLogger:
    """Structured JSON logging."""
    
    def __init__(self, name: str):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.DEBUG if settings.DEBUG else logging.INFO)
        
        # Console handler with JSON formatting
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter('%(message)s'))
        self.logger.addHandler(handler)
    
    def _log(self, level: str, message: str, **extra):
        """Log with structured data."""
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": level,
            "message": message,
            "service": extra.get("service", "unknown"),
            **extra
        }
        self.logger.info(json.dumps(log_data))
    
    def info(self, message: str, **extra):
        """Log info level."""
        self._log("INFO", message, **extra)
    
    def error(self, message: str, **extra):
        """Log error level."""
        self._log("ERROR", message, **extra)
    
    def warning(self, message: str, **extra):
        """Log warning level."""
        self._log("WARNING", message, **extra)
    
    def debug(self, message: str, **extra):
        """Log debug level."""
        self._log("DEBUG", message, **extra)


def get_logger(name: str) -> StructuredLogger:
    """Get structured logger instance."""
    return StructuredLogger(name)
