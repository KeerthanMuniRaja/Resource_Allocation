"""
API Routes – Data & ETL endpoints
"""
import os
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.etl import run_etl
from app.models import (
    Employee, Project, Allocation, Timesheet,
    Skill, EmployeeSkill, PipelineDemand, DataQualityScore
)

router = APIRouter(prefix="/api/data", tags=["Data & ETL"])

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data")


@router.post("/etl/run")
def trigger_etl():
    """Run the Phase 0 ETL pipeline on CSV files in the data directory."""
    try:
        scorecard = run_etl(DATA_DIR)
        return {"status": "success", "scorecard": scorecard}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/scorecard")
def get_scorecard(db: Session = Depends(get_db)):
    """Return the latest Data Quality Scorecard."""
    scores = db.query(DataQualityScore).order_by(DataQualityScore.run_timestamp.desc()).all()
    return [
        {
            "dataset_name": s.dataset_name,
            "metric_name": s.metric_name,
            "before_value": s.before_value,
            "after_value": s.after_value,
            "improvement_pct": s.improvement_pct,
        }
        for s in scores
    ]


@router.get("/employees")
def list_employees(
    status: str = None,
    coe: str = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """List employees with optional filters."""
    q = db.query(Employee)
    if status:
        q = q.filter(Employee.status == status)
    if coe:
        q = q.filter(Employee.coe == coe)
    total = q.count()
    employees = q.offset(offset).limit(limit).all()
    return {
        "total": total,
        "items": [
            {
                "employee_id": e.employee_id,
                "location": e.location,
                "role": e.role,
                "coe": e.coe,
                "coe_raw": e.coe_raw,
                "seniority_band": e.seniority_band,
                "join_date": str(e.join_date) if e.join_date else None,
                "status": e.status,
                "bench_start_date": str(e.bench_start_date) if e.bench_start_date else None,
            }
            for e in employees
        ],
    }


@router.get("/employees/{employee_id}")
def get_employee(employee_id: str, db: Session = Depends(get_db)):
    """Get a single employee with their skills and allocations."""
    emp = db.query(Employee).filter(Employee.employee_id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    skills = db.query(EmployeeSkill).filter(EmployeeSkill.employee_id == employee_id).all()
    allocs = db.query(Allocation).filter(Allocation.employee_id == employee_id).all()

    return {
        "employee_id": emp.employee_id,
        "location": emp.location,
        "role": emp.role,
        "coe": emp.coe,
        "seniority_band": emp.seniority_band,
        "status": emp.status,
        "bench_start_date": str(emp.bench_start_date) if emp.bench_start_date else None,
        "preferred_project_types": emp.preferred_project_types,
        "skills": [
            {
                "skill_id": s.skill_id,
                "proficiency_score": s.proficiency_score,
                "confidence": s.confidence,
                "is_assessed": s.is_assessed,
            }
            for s in skills
        ],
        "allocations": [
            {
                "allocation_id": a.allocation_id,
                "project_id": a.project_id,
                "fte_percentage": a.fte_percentage,
                "start_date": str(a.start_date) if a.start_date else None,
                "end_date": str(a.end_date) if a.end_date else None,
                "resourcing_status": a.resourcing_status,
            }
            for a in allocs
        ],
    }


@router.get("/projects")
def list_projects(
    status: str = None,
    allocation_class: str = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """List projects with optional filters."""
    q = db.query(Project)
    if status:
        q = q.filter(Project.status == status)
    if allocation_class:
        q = q.filter(Project.allocation_class == allocation_class)
    total = q.count()
    projects = q.offset(offset).limit(limit).all()
    return {
        "total": total,
        "items": [
            {
                "project_id": p.project_id,
                "client_id": p.client_id,
                "name": p.name,
                "start_date": str(p.start_date) if p.start_date else None,
                "end_date": str(p.end_date) if p.end_date else None,
                "status": p.status,
                "tech_coe": p.tech_coe,
                "billing_type": p.billing_type,
                "allocation_class": p.allocation_class,
                "complexity_score": p.complexity_score,
            }
            for p in projects
        ],
    }


@router.get("/pipeline")
def list_pipeline(
    status: str = None,
    deal_stage: str = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """List pipeline demand requests."""
    q = db.query(PipelineDemand)
    if status:
        q = q.filter(PipelineDemand.status == status)
    if deal_stage:
        q = q.filter(PipelineDemand.deal_stage == deal_stage)
    total = q.count()
    items = q.offset(offset).limit(limit).all()
    return {
        "total": total,
        "items": [
            {
                "request_id": d.request_id,
                "client_id": d.client_id,
                "role_needed": d.role_needed,
                "skills_required": d.skills_required,
                "skills_parsed": d.skills_parsed,
                "start_date": str(d.start_date) if d.start_date else None,
                "fte_pct": d.fte_pct,
                "deal_stage": d.deal_stage,
                "probability": d.probability,
                "status": d.status,
            }
            for d in items
        ],
    }


@router.get("/stats/overview")
def get_overview_stats(db: Session = Depends(get_db)):
    """Get high-level statistics for the dashboard."""
    total_employees = db.query(Employee).count()
    active_employees = db.query(Employee).filter(Employee.status == "Active").count()
    bench_employees = db.query(Employee).filter(Employee.status == "Bench").count()
    total_projects = db.query(Project).count()
    active_projects = db.query(Project).filter(Project.status == "Active").count()
    total_allocations = db.query(Allocation).count()
    real_allocations = db.query(Allocation).filter(Allocation.employee_id.isnot(None)).count()
    pipeline_count = db.query(PipelineDemand).count()
    unresourced = db.query(PipelineDemand).filter(PipelineDemand.status == "Unresourced").count()

    # COE distribution
    coe_dist = db.query(Employee.coe, db.query(Employee).filter(Employee.coe == Employee.coe).count).all()

    return {
        "employees": {
            "total": total_employees,
            "active": active_employees,
            "bench": bench_employees,
            "resigned": total_employees - active_employees - bench_employees,
        },
        "projects": {
            "total": total_projects,
            "active": active_projects,
        },
        "allocations": {
            "total": total_allocations,
            "real": real_allocations,
            "placeholder": total_allocations - real_allocations,
        },
        "pipeline": {
            "total": pipeline_count,
            "unresourced": unresourced,
        },
    }
