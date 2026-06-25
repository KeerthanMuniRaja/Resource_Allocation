"""
Engine E2: Resource Recommendation Engine
-------------------------------------------
Calculates a composite fit score (0-100) for each candidate employee
against a pipeline demand request.

Scoring dimensions (from the document):
  1. Skill Similarity (40%) – weighted by proficiency & confidence tier
  2. Availability / FTE (25%) – current allocations vs requested FTE
  3. Seniority Band Match (15%) – role/band alignment
  4. Historical Delivery Score (10%) – timesheet consistency
  5. Skill Adjacency Bonus (10%) – adjacent skills (e.g. PySpark ↔ Spark SQL)

Confidence weighting:
  project-demonstrated = 1.0x
  manager-validated    = 0.8x
  self-assessed        = 0.5x
"""
import json
from datetime import date, timedelta
from typing import List, Dict, Optional, Tuple
from collections import defaultdict

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    Employee, EmployeeSkill, Skill, Allocation,
    Timesheet, PipelineDemand, Recommendation
)


# ---------------------------------------------------------------------------
# Skill Adjacency Graph – skills that transfer to each other
# ---------------------------------------------------------------------------
ADJACENCY_GRAPH = {
    "PySpark": ["Spark SQL", "Pandas", "Databricks"],
    "Spark SQL": ["PySpark", "Databricks", "Snowflake"],
    "Snowflake": ["Redshift", "PostgreSQL", "Spark SQL", "Data Lake"],
    "Redshift": ["Snowflake", "PostgreSQL"],
    "dbt": ["ETL Pipelines", "Airflow", "incremental loads"],
    "Airflow": ["dbt", "ETL Pipelines"],
    "ETL Pipelines": ["dbt", "Airflow", "incremental loads"],
    "Docker": ["Kubernetes", "CI/CD"],
    "Kubernetes": ["Docker", "CI/CD", "Terraform"],
    "Terraform": ["Ansible", "CloudFormation", "Kubernetes"],
    "Ansible": ["Terraform", "CloudFormation", "Bash Shell"],
    "PowerBI": ["Tableau", "Looker"],
    "Tableau": ["PowerBI", "Looker"],
    "Machine Learning": ["Scikit-Learn", "XGBoost", "NLP"],
    "Scikit-Learn": ["Machine Learning", "XGBoost", "Pandas"],
    "XGBoost": ["Machine Learning", "Scikit-Learn"],
    "S3": ["EC2", "Lambda", "Glue"],
    "Glue": ["S3", "ETL Pipelines", "PySpark"],
    "Lambda": ["S3", "EC2"],
    "Scrum": ["Agile", "Stakeholder Management"],
    "Agile": ["Scrum", "Stakeholder Management"],
    "Python Scripts": ["Pandas", "Bash Shell"],
    "Pandas": ["PySpark", "Python Scripts", "Scikit-Learn"],
}

CONFIDENCE_WEIGHTS = {
    "project-demonstrated": 1.0,
    "manager-validated": 0.8,
    "self-assessed": 0.5,
}

SENIORITY_ORDER = ["Junior", "Mid", "Senior", "Lead", "Principal", "Director"]

# Scoring weights
W_SKILL = 0.40
W_AVAILABILITY = 0.25
W_SENIORITY = 0.15
W_HISTORY = 0.10
W_ADJACENCY = 0.10


class RecommendationEngine:
    """Ranks candidate employees for a pipeline demand request."""

    def __init__(self, db: Session):
        self.db = db
        self._skill_cache: Dict[str, Dict] = {}
        self._build_skill_cache()

    def _build_skill_cache(self):
        """Pre-load skill canonical names for lookups."""
        skills = self.db.query(Skill).all()
        for s in skills:
            self._skill_cache[s.skill_id] = {
                "canonical_name": s.canonical_name,
                "coe": s.coe,
                "category": s.category,
            }

    def recommend(
        self,
        request_id: str,
        top_k: int = 10,
        save: bool = True,
    ) -> List[Dict]:
        """
        Generate ranked recommendations for a pipeline demand.

        Returns list of dicts:
          [{employee_id, fit_score, skill_match, availability, seniority_match, historical, rank}]
        """
        demand = self.db.query(PipelineDemand).filter(
            PipelineDemand.request_id == request_id
        ).first()
        if not demand:
            return []

        # Get required skill IDs from E1 parsed output
        required_skill_ids = []
        if demand.skills_parsed:
            try:
                required_skill_ids = json.loads(demand.skills_parsed)
            except json.JSONDecodeError:
                pass

        required_role = demand.role_needed
        required_fte = demand.fte_pct or 100
        required_start = demand.start_date or date.today()

        # Get all active employees
        candidates = self.db.query(Employee).filter(
            Employee.status.in_(["Active", "Bench"])
        ).all()

        scored = []
        for emp in candidates:
            score_detail = self._score_candidate(
                emp, required_skill_ids, required_role,
                required_fte, required_start
            )
            if score_detail["total"] > 5:  # min threshold
                scored.append(score_detail)

        # Sort by total score descending
        scored.sort(key=lambda x: x["total"], reverse=True)
        top = scored[:top_k]

        # Assign ranks
        for i, s in enumerate(top):
            s["rank"] = i + 1

        # Save to DB
        if save and top:
            # Clear previous recommendations for this request
            self.db.query(Recommendation).filter(
                Recommendation.request_id == request_id
            ).delete()

            for s in top:
                rec = Recommendation(
                    request_id=request_id,
                    employee_id=s["employee_id"],
                    fit_score=s["total"],
                    skill_match_pct=s["skill_match"],
                    availability_pct=s["availability"],
                    seniority_match=s["seniority_match"],
                    historical_score=s["historical"],
                    rank=s["rank"],
                    status="Pending",
                )
                self.db.add(rec)
            self.db.commit()

        return top

    def _score_candidate(
        self,
        emp: Employee,
        required_skill_ids: List[str],
        required_role: str,
        required_fte: int,
        required_start: date,
    ) -> Dict:
        """Compute composite fit score for a single candidate."""

        # 1. Skill Match (0-100)
        skill_score = self._skill_match_score(emp.employee_id, required_skill_ids)

        # 2. Availability (0-100)
        avail_score = self._availability_score(emp.employee_id, required_fte, required_start)

        # 3. Seniority Match (0-100)
        seniority_score = self._seniority_score(emp, required_role)

        # 4. Historical Delivery (0-100)
        history_score = self._historical_score(emp.employee_id)

        # 5. Skill Adjacency Bonus (0-100)
        adjacency_score = self._adjacency_score(emp.employee_id, required_skill_ids)

        total = (
            skill_score * W_SKILL +
            avail_score * W_AVAILABILITY +
            seniority_score * W_SENIORITY +
            history_score * W_HISTORY +
            adjacency_score * W_ADJACENCY
        )

        return {
            "employee_id": emp.employee_id,
            "employee_name": f"{emp.role} - {emp.seniority_band}",
            "location": emp.location,
            "coe": emp.coe,
            "seniority_band": emp.seniority_band,
            "status": emp.status,
            "total": round(total, 2),
            "skill_match": round(skill_score, 2),
            "availability": round(avail_score, 2),
            "seniority_match": seniority_score > 50,
            "historical": round(history_score, 2),
            "adjacency": round(adjacency_score, 2),
            "rank": 0,
        }

    def _skill_match_score(self, employee_id: str, required_skill_ids: List[str]) -> float:
        """Score based on how many required skills the employee has, weighted by proficiency & confidence."""
        if not required_skill_ids:
            return 50.0  # neutral if no skills specified

        emp_skills = self.db.query(EmployeeSkill).filter(
            EmployeeSkill.employee_id == employee_id,
            EmployeeSkill.is_assessed == True,
        ).all()

        emp_skill_map = {}
        for es in emp_skills:
            emp_skill_map[es.skill_id] = {
                "proficiency": es.proficiency_score or 0,
                "confidence": es.confidence or "self-assessed",
            }

        if not emp_skill_map:
            return 0.0

        total_weight = 0.0
        matched_weight = 0.0

        for sid in required_skill_ids:
            total_weight += 5.0  # max proficiency
            if sid in emp_skill_map:
                prof = emp_skill_map[sid]["proficiency"]
                conf = CONFIDENCE_WEIGHTS.get(emp_skill_map[sid]["confidence"], 0.5)
                matched_weight += prof * conf

        return (matched_weight / total_weight) * 100 if total_weight > 0 else 0.0

    def _availability_score(self, employee_id: str, required_fte: int, start_date: date) -> float:
        """Score based on remaining FTE capacity at the required start date."""
        # Get current allocations overlapping with the required start date
        current_allocs = self.db.query(Allocation).filter(
            Allocation.employee_id == employee_id,
            Allocation.start_date <= start_date,
            Allocation.end_date >= start_date,
            Allocation.resourcing_status == "Confirmed",
        ).all()

        used_fte = sum(a.fte_percentage or 0 for a in current_allocs)
        available_fte = max(0, 100 - used_fte)

        if available_fte >= required_fte:
            return 100.0
        elif available_fte > 0:
            return (available_fte / required_fte) * 100
        else:
            return 0.0

    def _seniority_score(self, emp: Employee, required_role: str) -> float:
        """Score based on role/seniority alignment."""
        if not required_role:
            return 50.0

        # Simple matching: exact role match = 100, same seniority tier = 70, else 30
        if emp.role and emp.role.lower() == required_role.lower():
            return 100.0

        # Check seniority proximity
        emp_idx = _seniority_index(emp.seniority_band)
        # Map role to approximate seniority
        role_seniority_map = {
            "SE": 0, "SSE": 2, "PA": 2, "Enabler": 1,
            "Sol Con": 3, "Consultant": 2, "Manager": 4, "Director": 5,
        }
        req_idx = role_seniority_map.get(required_role, 2)
        diff = abs(emp_idx - req_idx)

        if diff == 0:
            return 90.0
        elif diff == 1:
            return 70.0
        elif diff == 2:
            return 40.0
        else:
            return 20.0

    def _historical_score(self, employee_id: str) -> float:
        """Score based on timesheet logging consistency."""
        ts_count = self.db.query(func.count(Timesheet.timesheet_id)).filter(
            Timesheet.employee_id == employee_id,
            Timesheet.date_rebuilt.isnot(None),
        ).scalar() or 0

        # Normalize: assume 250 working days/year as benchmark
        # More consistent logging = higher score
        if ts_count >= 200:
            return 100.0
        elif ts_count >= 100:
            return 80.0
        elif ts_count >= 50:
            return 60.0
        elif ts_count > 0:
            return 40.0
        else:
            return 20.0  # no data ≠ bad, just unknown

    def _adjacency_score(self, employee_id: str, required_skill_ids: List[str]) -> float:
        """Bonus score for having skills adjacent to required ones."""
        if not required_skill_ids:
            return 0.0

        emp_skills = self.db.query(EmployeeSkill).filter(
            EmployeeSkill.employee_id == employee_id,
            EmployeeSkill.is_assessed == True,
        ).all()
        emp_skill_names = set()
        for es in emp_skills:
            info = self._skill_cache.get(es.skill_id, {})
            if info.get("canonical_name"):
                emp_skill_names.add(info["canonical_name"])

        # For each required skill, check if the employee has adjacent skills
        adj_hits = 0
        adj_total = 0
        for sid in required_skill_ids:
            info = self._skill_cache.get(sid, {})
            cname = info.get("canonical_name", "")
            adjacents = ADJACENCY_GRAPH.get(cname, [])
            if adjacents:
                adj_total += len(adjacents)
                for adj in adjacents:
                    if adj in emp_skill_names:
                        adj_hits += 1

        return (adj_hits / max(adj_total, 1)) * 100

    def recommend_all(self, top_k: int = 10) -> Dict[str, List[Dict]]:
        """Generate recommendations for all unresourced demands."""
        demands = self.db.query(PipelineDemand).filter(
            PipelineDemand.status == "Unresourced"
        ).all()

        results = {}
        for demand in demands:
            recs = self.recommend(demand.request_id, top_k=top_k, save=True)
            results[demand.request_id] = recs

        return results


def _seniority_index(band: str) -> int:
    """Convert seniority band to numeric index."""
    mapping = {
        "Junior": 0, "Mid": 1, "Senior": 2,
        "Lead": 3, "Principal": 4, "Director": 5,
    }
    return mapping.get(band, 1)
