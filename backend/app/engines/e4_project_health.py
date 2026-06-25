"""
Engine E4: Project Health Monitor
-----------------------------------
Computes weekly project health scores and RAG status.

Health dimensions:
  1. Hours Drift – |actual_hours - expected_hours| / expected_hours
  2. Shadow Resource Count – employees on project with billing_type = "Shadow"
  3. Renewal Cliff – project ending within 30 days with no renewal/extension in pipeline
  4. Allocation Stability – % of allocated FTE that is "Confirmed" vs "Proposed"

RAG Thresholds:
  Green  : health_score >= 75
  Amber  : 50 <= health_score < 75
  Red    : health_score < 50
"""
from datetime import date, timedelta
from typing import Dict, List
from collections import defaultdict

from sqlalchemy import func, and_
from sqlalchemy.orm import Session

from app.models import (
    Project, Allocation, Timesheet, ProjectHealthScore, Employee
)


# RAG thresholds
GREEN_THRESHOLD = 75
AMBER_THRESHOLD = 50

# Scoring weights
W_HOURS_DRIFT = 0.35
W_SHADOW = 0.20
W_RENEWAL = 0.25
W_STABILITY = 0.20


class ProjectHealthMonitor:
    """Computes and stores weekly health snapshots for active projects."""

    def __init__(self, db: Session):
        self.db = db

    def compute_all(self, week_start: date = None) -> List[Dict]:
        """
        Compute health scores for all active projects.

        Returns list of health score dicts.
        """
        if week_start is None:
            # Snap to most recent Monday
            today = date.today()
            week_start = today - timedelta(days=today.weekday())

        week_end = week_start + timedelta(days=6)

        # Get all active projects with allocation_class = PROJECT or MANAGED_SERVICE
        active_projects = self.db.query(Project).filter(
            Project.status == "Active",
            Project.allocation_class.in_(["PROJECT", "MANAGED_SERVICE"]),
        ).all()

        results = []
        for proj in active_projects:
            score_data = self._score_project(proj, week_start, week_end)
            results.append(score_data)

            # Save to DB
            health = ProjectHealthScore(
                project_id=proj.project_id,
                week_start=week_start,
                health_score=score_data["health_score"],
                rag_status=score_data["rag_status"],
                hours_expected=score_data["hours_expected"],
                hours_actual=score_data["hours_actual"],
                hours_drift_pct=score_data["hours_drift_pct"],
                shadow_count=score_data["shadow_count"],
                renewal_risk=score_data["renewal_risk"],
                notes=score_data.get("notes", ""),
            )
            self.db.merge(health)

        self.db.commit()
        return results

    def _score_project(self, project: Project, week_start: date, week_end: date) -> Dict:
        """Compute health score for a single project."""

        # --- 1. Hours Drift ---
        hours_data = self._hours_analysis(project.project_id, week_start, week_end)
        hours_score = hours_data["score"]

        # --- 2. Shadow Count ---
        shadow_data = self._shadow_analysis(project.project_id, week_start)
        shadow_score = shadow_data["score"]

        # --- 3. Renewal Risk ---
        renewal_data = self._renewal_analysis(project, week_start)
        renewal_score = renewal_data["score"]

        # --- 4. Allocation Stability ---
        stability_data = self._stability_analysis(project.project_id, week_start)
        stability_score = stability_data["score"]

        # Composite score
        health_score = (
            hours_score * W_HOURS_DRIFT +
            shadow_score * W_SHADOW +
            renewal_score * W_RENEWAL +
            stability_score * W_STABILITY
        )

        # Determine RAG
        if health_score >= GREEN_THRESHOLD:
            rag = "Green"
        elif health_score >= AMBER_THRESHOLD:
            rag = "Amber"
        else:
            rag = "Red"

        # Build notes
        notes_parts = []
        if hours_data["drift_pct"] and abs(hours_data["drift_pct"]) > 20:
            notes_parts.append(f"Hours drift: {hours_data['drift_pct']:.1f}%")
        if shadow_data["count"] > 0:
            notes_parts.append(f"{shadow_data['count']} shadow resources")
        if renewal_data["at_risk"]:
            notes_parts.append(f"Renewal cliff: ends {project.end_date}")
        if stability_data["proposed_pct"] > 30:
            notes_parts.append(f"{stability_data['proposed_pct']:.0f}% allocations still Proposed")

        return {
            "project_id": project.project_id,
            "project_name": project.name,
            "client_id": project.client_id,
            "allocation_class": project.allocation_class,
            "health_score": round(health_score, 1),
            "rag_status": rag,
            "hours_expected": hours_data["expected"],
            "hours_actual": hours_data["actual"],
            "hours_drift_pct": hours_data["drift_pct"],
            "shadow_count": shadow_data["count"],
            "renewal_risk": renewal_data["at_risk"],
            "days_until_end": renewal_data["days_until_end"],
            "stability_pct": stability_data["confirmed_pct"],
            "notes": "; ".join(notes_parts) if notes_parts else "On track",
        }

    def _hours_analysis(self, project_id: str, week_start: date, week_end: date) -> Dict:
        """Analyze hours logged vs expected."""
        # Actual hours from timesheets
        actual = self.db.query(func.sum(Timesheet.hours_logged)).filter(
            Timesheet.project_id == project_id,
            Timesheet.date_rebuilt >= week_start,
            Timesheet.date_rebuilt <= week_end,
        ).scalar() or 0.0

        # Expected hours: FTE allocation × 40 hrs/week
        confirmed_allocs = self.db.query(Allocation).filter(
            Allocation.project_id == project_id,
            Allocation.resourcing_status == "Confirmed",
            Allocation.start_date <= week_end,
            Allocation.end_date >= week_start,
        ).all()

        expected = sum((a.fte_percentage or 100) / 100.0 * 40.0 for a in confirmed_allocs)

        drift_pct = None
        score = 100.0
        if expected > 0:
            drift_pct = ((actual - expected) / expected) * 100
            abs_drift = abs(drift_pct)
            if abs_drift <= 10:
                score = 100.0
            elif abs_drift <= 20:
                score = 80.0
            elif abs_drift <= 40:
                score = 50.0
            else:
                score = 20.0
        elif actual > 0:
            score = 60.0  # logging hours but no confirmed allocation
            drift_pct = 100.0

        return {
            "actual": round(actual, 1),
            "expected": round(expected, 1),
            "drift_pct": round(drift_pct, 1) if drift_pct is not None else None,
            "score": score,
        }

    def _shadow_analysis(self, project_id: str, ref_date: date) -> Dict:
        """Count shadow resources on the project."""
        # Shadow = employees allocated but project billing = Shadow
        project = self.db.query(Project).filter(Project.project_id == project_id).first()
        if project and project.billing_type == "Shadow":
            alloc_count = self.db.query(Allocation).filter(
                Allocation.project_id == project_id,
                Allocation.start_date <= ref_date,
                Allocation.end_date >= ref_date,
                Allocation.employee_id.isnot(None),
            ).count()
            score = max(0, 100 - alloc_count * 25)  # each shadow resource penalizes
            return {"count": alloc_count, "score": score}

        # Also check if multiple employees on billable project have very low hours (shadow detection)
        allocs = self.db.query(Allocation).filter(
            Allocation.project_id == project_id,
            Allocation.start_date <= ref_date,
            Allocation.end_date >= ref_date,
            Allocation.employee_id.isnot(None),
        ).all()

        shadow_count = 0
        for a in allocs:
            hours = self.db.query(func.sum(Timesheet.hours_logged)).filter(
                Timesheet.employee_id == a.employee_id,
                Timesheet.project_id == project_id,
                Timesheet.date_rebuilt >= ref_date - timedelta(days=30),
                Timesheet.date_rebuilt <= ref_date,
            ).scalar() or 0

            if hours < 10:  # less than 10 hours in a month = potential shadow
                shadow_count += 1

        score = max(0, 100 - shadow_count * 20)
        return {"count": shadow_count, "score": score}

    def _renewal_analysis(self, project: Project, ref_date: date) -> Dict:
        """Check if project is approaching end date without renewal."""
        if not project.end_date:
            return {"at_risk": False, "days_until_end": None, "score": 100.0}

        days_left = (project.end_date - ref_date).days

        if days_left < 0:
            return {"at_risk": True, "days_until_end": days_left, "score": 20.0}
        elif days_left <= 14:
            return {"at_risk": True, "days_until_end": days_left, "score": 30.0}
        elif days_left <= 30:
            return {"at_risk": True, "days_until_end": days_left, "score": 60.0}
        elif days_left <= 60:
            return {"at_risk": False, "days_until_end": days_left, "score": 80.0}
        else:
            return {"at_risk": False, "days_until_end": days_left, "score": 100.0}

    def _stability_analysis(self, project_id: str, ref_date: date) -> Dict:
        """Check allocation stability (Confirmed vs Proposed ratio)."""
        allocs = self.db.query(Allocation).filter(
            Allocation.project_id == project_id,
            Allocation.start_date <= ref_date,
            Allocation.end_date >= ref_date,
        ).all()

        if not allocs:
            return {"confirmed_pct": 100, "proposed_pct": 0, "score": 100.0}

        confirmed = sum(1 for a in allocs if a.resourcing_status == "Confirmed")
        proposed = len(allocs) - confirmed
        confirmed_pct = (confirmed / len(allocs)) * 100
        proposed_pct = (proposed / len(allocs)) * 100

        score = confirmed_pct  # direct mapping

        return {
            "confirmed_pct": round(confirmed_pct, 1),
            "proposed_pct": round(proposed_pct, 1),
            "score": score,
        }

    def get_dashboard_summary(self) -> Dict:
        """Get aggregated health summary for dashboard display."""
        latest_scores = self.db.query(ProjectHealthScore).order_by(
            ProjectHealthScore.week_start.desc()
        ).limit(500).all()

        # Group by project, take latest
        project_latest = {}
        for hs in latest_scores:
            if hs.project_id not in project_latest:
                project_latest[hs.project_id] = hs

        rag_counts = {"Green": 0, "Amber": 0, "Red": 0}
        for hs in project_latest.values():
            rag_counts[hs.rag_status] = rag_counts.get(hs.rag_status, 0) + 1

        return {
            "total_projects": len(project_latest),
            "rag_distribution": rag_counts,
            "avg_health_score": round(
                sum(hs.health_score for hs in project_latest.values()) / max(len(project_latest), 1),
                1
            ),
            "at_risk_projects": [
                {
                    "project_id": hs.project_id,
                    "health_score": hs.health_score,
                    "rag_status": hs.rag_status,
                    "notes": hs.notes,
                }
                for hs in project_latest.values()
                if hs.rag_status == "Red"
            ],
        }
