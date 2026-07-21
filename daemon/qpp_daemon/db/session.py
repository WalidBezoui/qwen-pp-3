"""SQLAlchemy session setup."""
from __future__ import annotations

from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine

from daemon.qpp_daemon.db.models import init_engine

# Global session factory will be set after engine initialization
SessionLocal: sessionmaker = sessionmaker(autocommit=False, autoflush=False)
