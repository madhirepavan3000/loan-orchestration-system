"""PostgreSQL database initialization script."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))

from shared.utils.db import engine
from shared.models.base import Base

def init_db():
    """Create all database tables."""
    print("Creating database tables...")
    Base.metadata.create_all(bind=engine)
    print("Database initialized successfully!")

if __name__ == "__main__":
    init_db()
