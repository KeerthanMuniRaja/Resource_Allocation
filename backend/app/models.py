"""
JMAN-RMS SQLAlchemy ORM Models
Maps the 7 core CSV datasets + system tables (recommendations, audit log, data-quality scores).
"""
from datetime import date, datetime
from typing import Optional, List
from sqlalchemy import String, Integer, Float, Date, DateTime, Text, ForeignKey, Boolean, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum

from app.database import Base


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------
class AllocationClass(str, enum.Enum):
    PERMANENT = "PERMANENT"
    PROJECT = "PROJECT"
    MANAGED_SERVICE = "MANAGED_SERVICE"
    INTERNAL = "INTERNAL"


class EmployeeStatus(str, enum.Enum):
    ACTIVE = "Active"
    BENCH = "Bench"
    RESIGNED = "Resigned"


class ProjectStatus(str, enum.Enum):
    ACTIVE = "Active"
    COMPLETED = "Completed"
    PIPELINE = "Pipeline"


class DealStage(str, enum.Enum):
    PROPOSAL = "Proposal"
    NEGOTIATION = "Negotiation"
    SIGNED = "Signed/Pre-staffing"


class ConfidenceLevel(str, enum.Enum):
    SELF_ASSESSED = "self-assessed"
    MANAGER_VALIDATED = "manager-validated"
    PROJECT_DEMONSTRATED = "project-demonstrated"


class RAGStatus(str, enum.Enum):
    GREEN = "Green"
    AMBER = "Amber"
    RED = "Red"


# ---------------------------------------------------------------------------
# Core Domain Tables (mapped from the 7 CSVs)
# ---------------------------------------------------------------------------
class Employee(Base):
    __tablename__ = "employees"

    employee_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    location: Mapped[Optional[str]] = mapped_column(String(50))
    role: Mapped[Optional[str]] = mapped_column(String(50))
    coe: Mapped[Optional[str]] = mapped_column(String(100))           # cleaned COE
    coe_raw: Mapped[Optional[str]] = mapped_column(String(100))       # original before mapping
    seniority_band: Mapped[Optional[str]] = mapped_column(String(30))
    join_date: Mapped[Optional[date]] = mapped_column(Date)
    manager_id: Mapped[Optional[str]] = mapped_column(String(20))
    status: Mapped[Optional[str]] = mapped_column(String(20))
    bench_start_date: Mapped[Optional[date]] = mapped_column(Date)
    preferred_project_types: Mapped[Optional[str]] = mapped_column(String(200))

    # Relationships
    allocations: Mapped[List["Allocation"]] = relationship(back_populates="employee")
    timesheets: Mapped[List["Timesheet"]] = relationship(back_populates="employee")
    skills: Mapped[List["EmployeeSkill"]] = relationship(back_populates="employee")


class Project(Base):
    __tablename__ = "projects"

    project_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    client_id: Mapped[Optional[str]] = mapped_column(String(20))
    name: Mapped[Optional[str]] = mapped_column(String(300))
    start_date: Mapped[Optional[date]] = mapped_column(Date)
    end_date: Mapped[Optional[date]] = mapped_column(Date)
    status: Mapped[Optional[str]] = mapped_column(String(20))
    tech_coe: Mapped[Optional[str]] = mapped_column(String(100))
    proposition_coe: Mapped[Optional[str]] = mapped_column(String(100))
    billing_type: Mapped[Optional[str]] = mapped_column(String(30))
    complexity_score: Mapped[Optional[int]] = mapped_column(Integer)
    allocation_class: Mapped[Optional[str]] = mapped_column(String(30))  # derived via heuristic

    # Relationships
    allocations: Mapped[List["Allocation"]] = relationship(back_populates="project")
    timesheets: Mapped[List["Timesheet"]] = relationship(back_populates="project")
    health_scores: Mapped[List["ProjectHealthScore"]] = relationship(back_populates="project")


class Allocation(Base):
    __tablename__ = "allocations"

    allocation_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    employee_id: Mapped[Optional[str]] = mapped_column(String(20), ForeignKey("employees.employee_id"))
    project_id: Mapped[Optional[str]] = mapped_column(String(20), ForeignKey("projects.project_id"))
    fte_percentage: Mapped[Optional[int]] = mapped_column(Integer)
    start_date: Mapped[Optional[date]] = mapped_column(Date)
    end_date: Mapped[Optional[date]] = mapped_column(Date)
    resourcing_status: Mapped[Optional[str]] = mapped_column(String(30))

    # Relationships
    employee: Mapped[Optional["Employee"]] = relationship(back_populates="allocations")
    project: Mapped[Optional["Project"]] = relationship(back_populates="allocations")


class Timesheet(Base):
    __tablename__ = "timesheets"

    timesheet_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    employee_id: Mapped[Optional[str]] = mapped_column(String(20), ForeignKey("employees.employee_id"))
    project_id: Mapped[Optional[str]] = mapped_column(String(20), ForeignKey("projects.project_id"))
    hours_logged: Mapped[Optional[float]] = mapped_column(Float)
    date_raw: Mapped[Optional[str]] = mapped_column(String(50))       # original corrupt "00:00.0"
    date_rebuilt: Mapped[Optional[date]] = mapped_column(Date)         # recovered from surrogate key
    is_billable: Mapped[Optional[bool]] = mapped_column(Boolean)       # derived from project billing type
    submitted_on: Mapped[Optional[date]] = mapped_column(Date)         # inferred

    # Relationships
    employee: Mapped[Optional["Employee"]] = relationship(back_populates="timesheets")
    project: Mapped[Optional["Project"]] = relationship(back_populates="timesheets")


class Skill(Base):
    __tablename__ = "skills"

    skill_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    coe: Mapped[Optional[str]] = mapped_column(String(100))           # Level 1: COE
    category: Mapped[Optional[str]] = mapped_column(String(100))      # Level 2: Skill Category
    subcategory: Mapped[Optional[str]] = mapped_column(String(100))   # Level 3: SubSkill
    canonical_name: Mapped[Optional[str]] = mapped_column(String(100))

    # Relationships
    employee_skills: Mapped[List["EmployeeSkill"]] = relationship(back_populates="skill")


class EmployeeSkill(Base):
    __tablename__ = "employee_skills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[str] = mapped_column(String(20), ForeignKey("employees.employee_id"))
    skill_id: Mapped[str] = mapped_column(String(20), ForeignKey("skills.skill_id"))
    proficiency_score: Mapped[Optional[int]] = mapped_column(Integer)   # 0-5
    confidence: Mapped[Optional[str]] = mapped_column(String(30))       # self-assessed | manager-validated | project-demonstrated
    is_assessed: Mapped[Optional[bool]] = mapped_column(Boolean)        # derived: False if score==0 and no evidence

    # Relationships
    employee: Mapped[Optional["Employee"]] = relationship(back_populates="skills")
    skill: Mapped[Optional["Skill"]] = relationship(back_populates="employee_skills")


class PipelineDemand(Base):
    __tablename__ = "pipeline_demand"

    request_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    client_id: Mapped[Optional[str]] = mapped_column(String(20))
    role_needed: Mapped[Optional[str]] = mapped_column(String(50))
    skills_required: Mapped[Optional[str]] = mapped_column(Text)       # free-text from SOW / HubSpot
    skills_parsed: Mapped[Optional[str]] = mapped_column(Text)         # JSON array of matched skill_ids (E1 output)
    start_date: Mapped[Optional[date]] = mapped_column(Date)
    fte_pct: Mapped[Optional[int]] = mapped_column(Integer)
    deal_stage: Mapped[Optional[str]] = mapped_column(String(50))
    probability: Mapped[Optional[float]] = mapped_column(Float)
    status: Mapped[Optional[str]] = mapped_column(String(30), default="Unresourced")

    # Relationships
    recommendations: Mapped[List["Recommendation"]] = relationship(back_populates="demand")


# ---------------------------------------------------------------------------
# System / AI Tables
# ---------------------------------------------------------------------------
class Recommendation(Base):
    """E2 output – ranked candidate list for each pipeline demand request."""
    __tablename__ = "recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(String(20), ForeignKey("pipeline_demand.request_id"))
    employee_id: Mapped[str] = mapped_column(String(20), ForeignKey("employees.employee_id"))
    fit_score: Mapped[float] = mapped_column(Float)           # 0-100
    skill_match_pct: Mapped[Optional[float]] = mapped_column(Float)
    availability_pct: Mapped[Optional[float]] = mapped_column(Float)
    seniority_match: Mapped[Optional[bool]] = mapped_column(Boolean)
    historical_score: Mapped[Optional[float]] = mapped_column(Float)
    rank: Mapped[Optional[int]] = mapped_column(Integer)
    status: Mapped[Optional[str]] = mapped_column(String(20), default="Pending")  # Pending|Accepted|Rejected
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    demand: Mapped[Optional["PipelineDemand"]] = relationship(back_populates="recommendations")


class AuditLog(Base):
    """Feedback flywheel – logs every accept / reject with reason."""
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recommendation_id: Mapped[int] = mapped_column(Integer, ForeignKey("recommendations.id"))
    action: Mapped[str] = mapped_column(String(20))            # "accept" | "reject" | "override"
    reason: Mapped[Optional[str]] = mapped_column(Text)
    performed_by: Mapped[Optional[str]] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ProjectHealthScore(Base):
    """E4 output – weekly health snapshot per project."""
    __tablename__ = "project_health_scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[str] = mapped_column(String(20), ForeignKey("projects.project_id"))
    week_start: Mapped[date] = mapped_column(Date)
    health_score: Mapped[float] = mapped_column(Float)          # 0-100
    rag_status: Mapped[str] = mapped_column(String(10))          # Green / Amber / Red
    hours_expected: Mapped[Optional[float]] = mapped_column(Float)
    hours_actual: Mapped[Optional[float]] = mapped_column(Float)
    hours_drift_pct: Mapped[Optional[float]] = mapped_column(Float)
    shadow_count: Mapped[Optional[int]] = mapped_column(Integer)
    renewal_risk: Mapped[Optional[bool]] = mapped_column(Boolean)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    project: Mapped[Optional["Project"]] = relationship(back_populates="health_scores")


class DataQualityScore(Base):
    """Phase 0 output – before/after data quality metrics."""
    __tablename__ = "data_quality_scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_name: Mapped[str] = mapped_column(String(50))
    metric_name: Mapped[str] = mapped_column(String(100))
    before_value: Mapped[Optional[float]] = mapped_column(Float)
    after_value: Mapped[Optional[float]] = mapped_column(Float)
    improvement_pct: Mapped[Optional[float]] = mapped_column(Float)
    run_timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
