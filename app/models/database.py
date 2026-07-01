"""
SQLAlchemy database engine & session factory.
Compatible with SQLAlchemy 2.0+
"""
import os
import logging
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase   # ✅ Fixed

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):   # ✅ Fixed — class instead of function call
    pass

_engine = None
SessionLocal = None


def get_engine():
    global _engine
    if _engine is None:
        db_url = os.getenv("DATABASE_URL", "postgresql://postgres:password@localhost:5432/realestate_leads")
        _engine = create_engine(db_url, pool_pre_ping=True, pool_size=10, max_overflow=20)
        logger.info("Database engine created")
    return _engine


def init_db():
    """Create all tables on startup."""
    from app.models.lead import Lead  # noqa: F401
    global SessionLocal
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    logger.info("✅ Database tables initialized")


def get_db():
    """Dependency — yields a DB session and closes it after use."""
    if SessionLocal is None:
        init_db()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()