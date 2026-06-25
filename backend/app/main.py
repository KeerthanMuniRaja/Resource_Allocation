"""
JMAN-RMS Backend – FastAPI Application Entry Point
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import init_db
from app.routers import data_routes, ai_routes

app = FastAPI(
    title="JMAN Resource Management System",
    description=(
        "AI-native resource allocation platform. "
        "Phase 0 ETL + 4 AI engines (Skill Parser, Recommendation, Demand Forecast, Project Health)."
    ),
    version="1.0.0",
)

# CORS – allow the React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(data_routes.router)
app.include_router(ai_routes.router)


@app.on_event("startup")
def on_startup():
    """Initialize the database on first run."""
    init_db()


@app.get("/")
def root():
    return {
        "service": "JMAN-RMS API",
        "version": "1.0.0",
        "docs": "/docs",
        "endpoints": {
            "etl": "/api/data/etl/run",
            "employees": "/api/data/employees",
            "projects": "/api/data/projects",
            "pipeline": "/api/data/pipeline",
            "scorecard": "/api/data/scorecard",
            "overview": "/api/data/stats/overview",
            "skill_parse": "/api/ai/skills/parse",
            "recommend": "/api/ai/recommend/{request_id}",
            "forecast": "/api/ai/forecast",
            "capacity_check": "/api/ai/forecast/capacity-check",
            "health": "/api/ai/health/summary",
            "audit_log": "/api/ai/audit-log",
        },
    }
