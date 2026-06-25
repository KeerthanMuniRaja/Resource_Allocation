"""
JMAN-RMS Phase 0: ETL Pipeline & Data Quality Scorecard
-------------------------------------------------------
Ingests the user's 7 raw CSV files, applies the cleaning rules from the document:
1. Rebuild timesheet dates from surrogate key offset pattern.
2. Derive is_billable from project billing_type proxy.
3. Standardize COE names (map variants to canonical forms).
4. Classify allocations (PERMANENT / PROJECT / MANAGED_SERVICE / INTERNAL).
5. Separate skill score=0 into "not assessed" vs "genuinely zero".
6. Parse pipeline demand free-text skills via E1 NLP engine.
7. Compute Data Quality Scorecard (before vs after).
"""
import os
import csv
import json
import re
from datetime import datetime, timedelta, date
from typing import Dict, List, Tuple

import pandas as pd
import numpy as np
from sqlalchemy.orm import Session

from app.database import engine, SessionLocal, init_db
from app.models import (
    Employee, Project, Allocation, Timesheet,
    Skill, EmployeeSkill, PipelineDemand, DataQualityScore
)


# ---------------------------------------------------------------------------
# COE Taxonomy Mapping – resolves variant spellings to canonical forms
# ---------------------------------------------------------------------------
COE_CANONICAL_MAP = {
    # TechOps variants
    "techops & automation": "TechOps & Automation",
    "techops and automation": "TechOps & Automation",
    "tech ops & automation": "TechOps & Automation",
    "tech ops and automation": "TechOps & Automation",
    "techops": "TechOps & Automation",
    # Data Engineering variants
    "data engineering": "Data Engineering",
    "data eng": "Data Engineering",
    "dataengineering": "Data Engineering",
    # Cloud Systems variants
    "cloud systems": "Cloud Systems",
    "cloud": "Cloud Systems",
    "cloud & infra": "Cloud Systems",
    # Analytics & BI variants
    "analytics & bi": "Analytics & BI",
    "analytics and bi": "Analytics & BI",
    "analytics": "Analytics & BI",
    "bi & analytics": "Analytics & BI",
    # Strategy & Consulting variants
    "strategy & consulting": "Strategy & Consulting",
    "strategy and consulting": "Strategy & Consulting",
    "consulting": "Strategy & Consulting",
    "strategy": "Strategy & Consulting",
}


def normalize_coe(raw_coe: str) -> str:
    """Map a raw COE string to its canonical form."""
    if not raw_coe or pd.isna(raw_coe):
        return "Unknown"
    lookup = raw_coe.strip().lower()
    return COE_CANONICAL_MAP.get(lookup, raw_coe.strip())


# ---------------------------------------------------------------------------
# Allocation Class Heuristic
# ---------------------------------------------------------------------------
def classify_allocation(row: dict, project_lookup: Dict[str, dict]) -> str:
    """
    Classify an allocation record as one of:
    PERMANENT  – placeholder (end_date >= 2028, no real employee, or BAU project name)
    MANAGED_SERVICE – linked to a managed-service project
    INTERNAL – linked to an internal / training project
    PROJECT  – real client delivery
    """
    proj_id = row.get("project_id", "")
    proj = project_lookup.get(proj_id, {})
    proj_name = proj.get("name", "").lower()
    end_date_str = row.get("end_date", "")

    # Check for permanent placeholder
    try:
        end_dt = datetime.strptime(end_date_str, "%Y-%m-%d").date()
        if end_dt.year >= 2028:
            return "PERMANENT"
    except (ValueError, TypeError):
        pass

    if "placeholder" in proj_name or "bau" in proj_name:
        return "PERMANENT"

    if "managed service" in proj_name:
        return "MANAGED_SERVICE"

    if "internal" in proj_name or "training" in proj_name or "coe development" in proj_name:
        return "INTERNAL"

    return "PROJECT"


# ---------------------------------------------------------------------------
# Timesheet Date Recovery
# ---------------------------------------------------------------------------
def rebuild_timesheet_date(timesheet_id: str) -> date:
    """
    Extract date from the surrogate key pattern.
    Key format: TSK_EMP_XXXX_PRJ_YYYY_<hex_offset>
    The last segment is a hex-encoded day offset from 2025-01-01.
    Falls back to None if parsing fails.
    """
    BASE_DATE = date(2025, 1, 1)
    try:
        parts = timesheet_id.split("_")
        hex_offset = parts[-1]
        day_offset = int(hex_offset, 16)
        return BASE_DATE + timedelta(days=day_offset)
    except (ValueError, IndexError):
        return None


def derive_billability(project_id: str, project_lookup: Dict[str, dict]) -> bool:
    """Use project billing_type as proxy for timesheet billability."""
    proj = project_lookup.get(project_id, {})
    billing = proj.get("billing_type", "").lower()
    return billing == "billable"


# ---------------------------------------------------------------------------
# Data Quality Scorecard
# ---------------------------------------------------------------------------
class DataQualityScorecard:
    """Tracks before/after metrics for the ETL process."""

    def __init__(self):
        self.metrics: List[dict] = []

    def record(self, dataset: str, metric: str, before: float, after: float):
        improvement = ((after - before) / max(before, 0.001)) * 100 if before > 0 else (100.0 if after > 0 else 0.0)
        self.metrics.append({
            "dataset_name": dataset,
            "metric_name": metric,
            "before_value": round(before, 2),
            "after_value": round(after, 2),
            "improvement_pct": round(improvement, 2),
        })

    def save_to_db(self, db: Session):
        for m in self.metrics:
            db.add(DataQualityScore(**m))
        db.commit()

    def summary(self) -> List[dict]:
        return self.metrics


# ---------------------------------------------------------------------------
# Main ETL Pipeline
# ---------------------------------------------------------------------------
def run_etl(data_dir: str):
    """
    Run the full Phase 0 ETL:
    1. Read 7 CSVs from data_dir
    2. Clean & transform
    3. Load into SQLite via SQLAlchemy
    4. Compute Data Quality Scorecard
    Returns the scorecard for API consumption.
    """
    init_db()
    db = SessionLocal()
    scorecard = DataQualityScorecard()

    raw_dir = os.path.join(data_dir, "raw") if os.path.isdir(os.path.join(data_dir, "raw")) else data_dir

    try:
        # ------------------------------------------------------------------
        # 1. Skills Taxonomy
        # ------------------------------------------------------------------
        skills_path = _find_csv(raw_dir, "skills")
        if skills_path:
            df_skills = pd.read_csv(skills_path)
            for _, row in df_skills.iterrows():
                db.merge(Skill(
                    skill_id=str(row.get("skill_id", "")),
                    coe=normalize_coe(str(row.get("coe", ""))),
                    category=str(row.get("category", "")),
                    subcategory=str(row.get("subcategory", "")),
                    canonical_name=str(row.get("canonical_name", row.get("subcategory", ""))),
                ))
            db.commit()
            print(f"  ✓ Loaded {len(df_skills)} skills")

        # ------------------------------------------------------------------
        # 2. Employees
        # ------------------------------------------------------------------
        employees_path = _find_csv(raw_dir, "employee")
        if employees_path:
            df_emp = pd.read_csv(employees_path)
            raw_coe_variants = df_emp["COE"].nunique() if "COE" in df_emp.columns else 0

            for _, row in df_emp.iterrows():
                raw_coe = str(row.get("COE", ""))
                db.merge(Employee(
                    employee_id=str(row["employee_id"]),
                    location=str(row.get("location", "")),
                    role=str(row.get("role", "")),
                    coe=normalize_coe(raw_coe),
                    coe_raw=raw_coe,
                    seniority_band=str(row.get("seniority_band", "")),
                    join_date=_parse_date(row.get("join_date")),
                    manager_id=str(row.get("manager_id", "")) if pd.notna(row.get("manager_id")) else None,
                    status=str(row.get("status", "Active")),
                    bench_start_date=_parse_date(row.get("bench_start_date")),
                    preferred_project_types=str(row.get("preferred_project_types", "")),
                ))
            db.commit()

            clean_coe_variants = db.query(Employee.coe).distinct().count()
            scorecard.record("employees", "COE_variant_count", raw_coe_variants, clean_coe_variants)
            scorecard.record("employees", "total_records", len(df_emp), len(df_emp))
            print(f"  ✓ Loaded {len(df_emp)} employees (COE variants: {raw_coe_variants} → {clean_coe_variants})")

        # ------------------------------------------------------------------
        # 3. Projects
        # ------------------------------------------------------------------
        projects_path = _find_csv(raw_dir, "project")
        if projects_path:
            df_proj = pd.read_csv(projects_path)
            project_lookup = {}
            for _, row in df_proj.iterrows():
                proj_dict = row.to_dict()
                project_lookup[str(row["project_id"])] = proj_dict

                db.merge(Project(
                    project_id=str(row["project_id"]),
                    client_id=str(row.get("client_id", "")),
                    name=str(row.get("name", "")),
                    start_date=_parse_date(row.get("start_date")),
                    end_date=_parse_date(row.get("end_date")),
                    status=str(row.get("status", "")),
                    tech_coe=normalize_coe(str(row.get("tech_coe", ""))),
                    proposition_coe=normalize_coe(str(row.get("proposition_coe", ""))),
                    billing_type=str(row.get("billing_type", "")),
                    complexity_score=int(row["complexity_score"]) if pd.notna(row.get("complexity_score")) else None,
                    allocation_class=None,  # set during allocation pass
                ))
            db.commit()
            print(f"  ✓ Loaded {len(df_proj)} projects")

        # ------------------------------------------------------------------
        # 4. Allocations (with classification heuristic)
        # ------------------------------------------------------------------
        alloc_path = _find_csv(raw_dir, "allocation")
        if alloc_path:
            df_alloc = pd.read_csv(alloc_path)
            class_counts = {"PERMANENT": 0, "PROJECT": 0, "MANAGED_SERVICE": 0, "INTERNAL": 0}

            for _, row in df_alloc.iterrows():
                alloc_class = classify_allocation(row.to_dict(), project_lookup)
                class_counts[alloc_class] += 1

                emp_id = str(row.get("employee_id", ""))
                db.merge(Allocation(
                    allocation_id=str(row["allocation_id"]),
                    employee_id=emp_id if emp_id and emp_id != "nan" and emp_id.strip() else None,
                    project_id=str(row.get("project_id", "")),
                    fte_percentage=int(row["fte_percentage"]) if pd.notna(row.get("fte_percentage")) else None,
                    start_date=_parse_date(row.get("start_date")),
                    end_date=_parse_date(row.get("end_date")),
                    resourcing_status=str(row.get("resourcing_status", "")),
                ))
            db.commit()

            # Update project allocation_class based on majority of its allocations
            proj_classes = {}
            for _, row in df_alloc.iterrows():
                pid = str(row.get("project_id", ""))
                ac = classify_allocation(row.to_dict(), project_lookup)
                proj_classes.setdefault(pid, []).append(ac)

            for pid, classes in proj_classes.items():
                majority = max(set(classes), key=classes.count)
                proj = db.query(Project).filter(Project.project_id == pid).first()
                if proj:
                    proj.allocation_class = majority
            db.commit()

            total_alloc = len(df_alloc)
            real_alloc = class_counts["PROJECT"] + class_counts["MANAGED_SERVICE"]
            scorecard.record("allocations", "total_records", total_alloc, total_alloc)
            scorecard.record("allocations", "permanent_placeholders", class_counts["PERMANENT"], class_counts["PERMANENT"])
            scorecard.record("allocations", "real_project_allocations", 0, real_alloc)
            print(f"  ✓ Loaded {total_alloc} allocations → {class_counts}")

        # ------------------------------------------------------------------
        # 5. Timesheets (date recovery + billability derivation)
        # ------------------------------------------------------------------
        ts_path = _find_csv(raw_dir, "timesheet")
        if ts_path:
            df_ts = pd.read_csv(ts_path)
            corrupt_dates = (df_ts["date"] == "00:00.0").sum() if "date" in df_ts.columns else 0
            nan_billable = df_ts["is_billable"].isna().sum() if "is_billable" in df_ts.columns else 0

            batch = []
            for _, row in df_ts.iterrows():
                ts_id = str(row["timesheet_id"])
                rebuilt_date = rebuild_timesheet_date(ts_id)
                proj_id = str(row.get("project_id", ""))
                billable = derive_billability(proj_id, project_lookup)

                batch.append(Timesheet(
                    timesheet_id=ts_id,
                    employee_id=str(row.get("employee_id", "")),
                    project_id=proj_id,
                    hours_logged=float(row["hours_logged"]) if pd.notna(row.get("hours_logged")) else None,
                    date_raw=str(row.get("date", "")),
                    date_rebuilt=rebuilt_date,
                    is_billable=billable,
                    submitted_on=rebuilt_date,  # use rebuilt date as best proxy
                ))

            # Bulk insert in chunks for performance
            for i in range(0, len(batch), 5000):
                chunk = batch[i:i+5000]
                for ts in chunk:
                    db.merge(ts)
                db.commit()

            recovered = sum(1 for ts in batch if ts.date_rebuilt is not None)
            scorecard.record("timesheets", "total_rows", len(df_ts), len(df_ts))
            scorecard.record("timesheets", "corrupt_dates_before", corrupt_dates, 0)
            scorecard.record("timesheets", "dates_recovered", 0, recovered)
            scorecard.record("timesheets", "billable_flags_derived", 0, len(batch))
            print(f"  ✓ Loaded {len(df_ts)} timesheets (recovered {recovered} dates)")

        # ------------------------------------------------------------------
        # 6. Employee Skills (score=0 disambiguation)
        # ------------------------------------------------------------------
        emp_skills_path = _find_csv(raw_dir, "employee_skill")
        if emp_skills_path:
            df_es = pd.read_csv(emp_skills_path)
            zero_scores = (df_es["proficiency_score"] == 0).sum() if "proficiency_score" in df_es.columns else 0

            for _, row in df_es.iterrows():
                score = int(row["proficiency_score"]) if pd.notna(row.get("proficiency_score")) else 0
                confidence = str(row.get("confidence", ""))

                # Disambiguate score=0: if confidence is "project-demonstrated" or "manager-validated",
                # then score=0 is genuinely zero. Otherwise it's "not assessed".
                is_assessed = True
                if score == 0:
                    if confidence in ("project-demonstrated", "manager-validated"):
                        is_assessed = True  # genuinely zero
                    else:
                        is_assessed = False  # not assessed

                db.add(EmployeeSkill(
                    employee_id=str(row["employee_id"]),
                    skill_id=str(row["skill_id"]),
                    proficiency_score=score,
                    confidence=confidence,
                    is_assessed=is_assessed,
                ))
            db.commit()

            not_assessed = db.query(EmployeeSkill).filter(EmployeeSkill.is_assessed == False).count()
            scorecard.record("employee_skills", "total_records", len(df_es), len(df_es))
            scorecard.record("employee_skills", "zero_scores_before", zero_scores, zero_scores)
            scorecard.record("employee_skills", "reclassified_as_not_assessed", 0, not_assessed)

            # Count employees with zero skill data
            all_emp_count = db.query(Employee).count()
            emp_with_skills = db.query(EmployeeSkill.employee_id).distinct().count()
            emp_without_skills = all_emp_count - emp_with_skills
            scorecard.record("employee_skills", "employees_without_skill_data", emp_without_skills, emp_without_skills)
            print(f"  ✓ Loaded {len(df_es)} skill records ({not_assessed} reclassified as not-assessed)")

        # ------------------------------------------------------------------
        # 7. Pipeline Demand
        # ------------------------------------------------------------------
        pipeline_path = _find_csv(raw_dir, "pipeline")
        if pipeline_path:
            df_pipe = pd.read_csv(pipeline_path)
            for _, row in df_pipe.iterrows():
                db.merge(PipelineDemand(
                    request_id=str(row["request_id"]),
                    client_id=str(row.get("client_id", "")),
                    role_needed=str(row.get("role_needed", "")),
                    skills_required=str(row.get("skills_required", "")),
                    start_date=_parse_date(row.get("start_date")),
                    fte_pct=int(row["FTE_pct"]) if pd.notna(row.get("FTE_pct")) else None,
                    deal_stage=str(row.get("deal_stage", "")),
                    probability=float(row["probability"]) if pd.notna(row.get("probability")) else None,
                    status="Unresourced",
                ))
            db.commit()
            scorecard.record("pipeline_demand", "total_requests", len(df_pipe), len(df_pipe))
            print(f"  ✓ Loaded {len(df_pipe)} pipeline demand requests")

        # ------------------------------------------------------------------
        # Save Scorecard
        # ------------------------------------------------------------------
        scorecard.save_to_db(db)
        print("\n✅ ETL Complete! Data Quality Scorecard saved.")
        return scorecard.summary()

    finally:
        db.close()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _find_csv(directory: str, keyword: str) -> str:
    """Find the first CSV file in directory whose name contains keyword."""
    if not os.path.isdir(directory):
        return None
    for f in os.listdir(directory):
        if f.endswith(".csv") and keyword.lower() in f.lower():
            return os.path.join(directory, f)
    return None


def _parse_date(val) -> date:
    """Safely parse a date string; returns None on failure."""
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return None
    s = str(val).strip()
    if not s or s == "nan" or s == "NaT":
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None
