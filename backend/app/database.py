"""
JMAN-RMS Database Configuration
SQLAlchemy + SQLite for local development.
The user's 7 CSV files will be ingested into this database via the ETL pipeline.
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

DB_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "processed")
os.makedirs(DB_DIR, exist_ok=True)
DATABASE_URL = f"sqlite:///{os.path.join(DB_DIR, 'jman_rms.db')}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False}, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI dependency – yields a DB session and auto-closes."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables defined by ORM models."""
    from app.models import (  # noqa: F401 – import so Base registers the tables
        Employee, Project, Allocation, Timesheet,
        Skill, EmployeeSkill, PipelineDemand,
        Recommendation, AuditLog, DataQualityScore
    )
    Base.metadata.create_all(bind=engine)
