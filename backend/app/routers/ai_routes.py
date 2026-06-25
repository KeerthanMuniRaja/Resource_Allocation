"""
API Routes – AI Engine endpoints (E1-E4 + Feedback Flywheel)
"""
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from sqlalchemy.orm import Session

from app.database import get_db
from app.engines.e1_skill_parser import NLPSkillParser
from app.engines.e2_recommendation import RecommendationEngine
from app.engines.e3_demand_forecast import DemandForecastEngine
from app.engines.e4_project_health import ProjectHealthMonitor
from app.models import Recommendation, AuditLog, PipelineDemand

router = APIRouter(prefix="/api/ai", tags=["AI Engines"])


# ---------------------------------------------------------------------------
# E1: Skill Parsing
# ---------------------------------------------------------------------------
class SkillParseRequest(BaseModel):
    text: str
    top_k: int = 10


@router.post("/skills/parse")
def parse_skills(req: SkillParseRequest, db: Session = Depends(get_db)):
    """Parse free-text and return matched canonical skills."""
    parser = NLPSkillParser(db)
    results = parser.parse(req.text, top_k=req.top_k)
    return {"parsed_skills": results}


@router.post("/skills/parse-demand/{request_id}")
def parse_demand_skills(request_id: str, db: Session = Depends(get_db)):
    """Parse skills for a specific pipeline demand request."""
    parser = NLPSkillParser(db)
    results = parser.parse_and_save(request_id)
    return {"request_id": request_id, "parsed_skills": results}


@router.post("/skills/parse-all")
def parse_all_demands(db: Session = Depends(get_db)):
    """Parse all unprocessed pipeline demands."""
    parser = NLPSkillParser(db)
    results = parser.parse_all_demands()
    return {"processed": len(results), "results": results}


# ---------------------------------------------------------------------------
# E2: Recommendations
# ---------------------------------------------------------------------------
@router.get("/recommend/{request_id}")
def get_recommendations(request_id: str, top_k: int = 10, db: Session = Depends(get_db)):
    """Generate or retrieve recommendations for a pipeline demand."""
    engine = RecommendationEngine(db)
    recs = engine.recommend(request_id, top_k=top_k)
    return {"request_id": request_id, "recommendations": recs}


@router.post("/recommend/all")
def recommend_all(top_k: int = 10, db: Session = Depends(get_db)):
    """Generate recommendations for all unresourced demands."""
    engine = RecommendationEngine(db)
    results = engine.recommend_all(top_k=top_k)
    return {"processed": len(results), "results": {k: len(v) for k, v in results.items()}}


# ---------------------------------------------------------------------------
# Feedback Flywheel (Accept / Reject / Override)
# ---------------------------------------------------------------------------
class FeedbackRequest(BaseModel):
    action: str  # "accept" | "reject" | "override"
    reason: Optional[str] = None
    performed_by: Optional[str] = None


@router.post("/recommend/{recommendation_id}/feedback")
def submit_feedback(recommendation_id: int, req: FeedbackRequest, db: Session = Depends(get_db)):
    """Log an accept/reject/override action for a recommendation."""
    rec = db.query(Recommendation).filter(Recommendation.id == recommendation_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Recommendation not found")

    if req.action not in ("accept", "reject", "override"):
        raise HTTPException(status_code=400, detail="Action must be accept, reject, or override")

    # Update recommendation status
    rec.status = "Accepted" if req.action == "accept" else "Rejected"
    
    # If accepted, update the pipeline demand status
    if req.action == "accept":
        demand = db.query(PipelineDemand).filter(
            PipelineDemand.request_id == rec.request_id
        ).first()
        if demand:
            demand.status = "Resourced"

    # Log the audit entry
    audit = AuditLog(
        recommendation_id=recommendation_id,
        action=req.action,
        reason=req.reason,
        performed_by=req.performed_by,
    )
    db.add(audit)
    db.commit()

    return {
        "status": "logged",
        "recommendation_id": recommendation_id,
        "action": req.action,
        "reason": req.reason,
    }


@router.get("/audit-log")
def get_audit_log(limit: int = 50, db: Session = Depends(get_db)):
    """Retrieve recent audit log entries."""
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": log.id,
            "recommendation_id": log.recommendation_id,
            "action": log.action,
            "reason": log.reason,
            "performed_by": log.performed_by,
            "created_at": str(log.created_at),
        }
        for log in logs
    ]


# ---------------------------------------------------------------------------
# E3: Demand Forecasting
# ---------------------------------------------------------------------------
@router.get("/forecast")
def get_forecast(months: int = 6, db: Session = Depends(get_db)):
    """Get demand vs supply forecast."""
    engine = DemandForecastEngine(db)
    return engine.forecast(months=months)


class CapacityCheckRequest(BaseModel):
    coe: Optional[str] = None
    role: str
    fte_pct: int = 100
    start_date: str  # ISO format


@router.post("/forecast/capacity-check")
def capacity_check(req: CapacityCheckRequest, db: Session = Depends(get_db)):
    """Commercial team 'Can we take this on?' sandbox."""
    engine = DemandForecastEngine(db)
    start = date.fromisoformat(req.start_date)
    return engine.capacity_check(req.coe, req.role, req.fte_pct, start)


# ---------------------------------------------------------------------------
# E4: Project Health
# ---------------------------------------------------------------------------
@router.post("/health/compute")
def compute_health(db: Session = Depends(get_db)):
    """Compute health scores for all active projects."""
    monitor = ProjectHealthMonitor(db)
    results = monitor.compute_all()
    return {"computed": len(results), "results": results}


@router.get("/health/summary")
def health_summary(db: Session = Depends(get_db)):
    """Get project health dashboard summary."""
    monitor = ProjectHealthMonitor(db)
    return monitor.get_dashboard_summary()
