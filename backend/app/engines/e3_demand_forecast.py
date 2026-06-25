"""
Engine E3: Demand Forecasting Engine
--------------------------------------
Aggregates HubSpot pipeline deals × win probability to project expected
role demand over a 6-month horizon. Compares against supply (expiring
allocations + bench employees) to compute capacity gaps.

Output:
  - Monthly expected demand by COE / role (probability-weighted FTE)
  - Monthly supply (expiring allocations freeing up capacity + bench)
  - Gap = Supply - Demand (negative = shortfall)
"""
from datetime import date, timedelta
from typing import Dict, List
from collections import defaultdict

from sqlalchemy import func, and_
from sqlalchemy.orm import Session

from app.models import (
    PipelineDemand, Allocation, Employee, Project
)


class DemandForecastEngine:
    """Projects demand vs supply gaps over a 6-month outlook."""

    def __init__(self, db: Session):
        self.db = db

    def forecast(self, months: int = 6) -> Dict:
        """
        Run the full demand-vs-supply forecast.

        Returns:
        {
            "months": [
                {
                    "month": "2025-07",
                    "demand_by_coe": {"Data Engineering": 4.2, ...},
                    "demand_by_role": {"SSE": 2.1, ...},
                    "supply_expiring": 3,
                    "supply_bench": 5,
                    "supply_total": 8,
                    "demand_total": 6.5,
                    "gap": 1.5,  // positive = surplus, negative = shortfall
                },
                ...
            ],
            "summary": {
                "total_demand_fte": 35.2,
                "total_supply_fte": 28.0,
                "overall_gap": -7.2,
                "critical_coes": ["Data Engineering"],
            }
        }
        """
        today = date.today()
        month_data = []
        total_demand = 0.0
        total_supply = 0.0
        coe_demand_totals = defaultdict(float)

        for m in range(months):
            month_start = _month_offset(today, m)
            month_end = _month_offset(today, m + 1) - timedelta(days=1)
            month_label = month_start.strftime("%Y-%m")

            # --- DEMAND: probability-weighted FTE from pipeline ---
            demands = self.db.query(PipelineDemand).filter(
                PipelineDemand.start_date >= month_start,
                PipelineDemand.start_date <= month_end,
            ).all()

            demand_by_coe = defaultdict(float)
            demand_by_role = defaultdict(float)
            month_demand_total = 0.0

            for d in demands:
                weighted_fte = (d.fte_pct or 100) / 100.0 * (d.probability or 0.5)
                role = d.role_needed or "Unknown"
                # Map role to COE (approximate via demand)
                coe = self._infer_coe_from_demand(d)
                demand_by_coe[coe] += weighted_fte
                demand_by_role[role] += weighted_fte
                month_demand_total += weighted_fte
                coe_demand_totals[coe] += weighted_fte

            # --- SUPPLY: expiring allocations freeing capacity ---
            expiring_allocs = self.db.query(Allocation).filter(
                Allocation.end_date >= month_start,
                Allocation.end_date <= month_end,
                Allocation.resourcing_status == "Confirmed",
                Allocation.employee_id.isnot(None),
            ).all()
            supply_expiring = len(expiring_allocs)

            # --- SUPPLY: bench employees ---
            bench_employees = self.db.query(Employee).filter(
                Employee.status == "Bench",
            ).count()

            supply_total = supply_expiring + bench_employees
            gap = supply_total - month_demand_total

            month_data.append({
                "month": month_label,
                "demand_by_coe": dict(demand_by_coe),
                "demand_by_role": dict(demand_by_role),
                "supply_expiring": supply_expiring,
                "supply_bench": bench_employees,
                "supply_total": round(supply_total, 2),
                "demand_total": round(month_demand_total, 2),
                "gap": round(gap, 2),
            })

            total_demand += month_demand_total
            total_supply += supply_total

        # Identify critical COEs (demand > supply proxy threshold)
        avg_monthly_supply = total_supply / max(months, 1)
        critical_coes = [
            coe for coe, demand in coe_demand_totals.items()
            if demand / max(months, 1) > avg_monthly_supply * 0.3
        ]

        return {
            "months": month_data,
            "summary": {
                "total_demand_fte": round(total_demand, 2),
                "total_supply_fte": round(total_supply, 2),
                "overall_gap": round(total_supply - total_demand, 2),
                "critical_coes": critical_coes,
            },
        }

    def capacity_check(self, coe: str, role: str, fte_pct: int, start_date: date) -> Dict:
        """
        Commercial team "Can we take this on?" sandbox query.

        Returns:
        {
            "can_fulfill": True/False,
            "available_candidates": 3,
            "gap_roles": ["SSE"],
            "earliest_start": "2025-08-01",
            "confidence": 0.75,
        }
        """
        # Find available employees in the requested COE/role
        candidates = self.db.query(Employee).filter(
            Employee.status.in_(["Active", "Bench"]),
            Employee.coe == coe if coe else True,
        ).all()

        available = []
        for emp in candidates:
            # Check FTE capacity at start_date
            current_allocs = self.db.query(Allocation).filter(
                Allocation.employee_id == emp.employee_id,
                Allocation.start_date <= start_date,
                Allocation.end_date >= start_date,
                Allocation.resourcing_status == "Confirmed",
            ).all()
            used_fte = sum(a.fte_percentage or 0 for a in current_allocs)
            free_fte = 100 - used_fte

            if free_fte >= fte_pct:
                available.append({
                    "employee_id": emp.employee_id,
                    "free_fte": free_fte,
                    "seniority": emp.seniority_band,
                    "status": emp.status,
                })

        can_fulfill = len(available) > 0

        # If we can't fulfill at start_date, find earliest date we could
        earliest = start_date
        if not can_fulfill:
            # Check next 90 days
            for day_offset in range(1, 91):
                check_date = start_date + timedelta(days=day_offset)
                for emp in candidates:
                    allocs = self.db.query(Allocation).filter(
                        Allocation.employee_id == emp.employee_id,
                        Allocation.start_date <= check_date,
                        Allocation.end_date >= check_date,
                        Allocation.resourcing_status == "Confirmed",
                    ).all()
                    used = sum(a.fte_percentage or 0 for a in allocs)
                    if 100 - used >= fte_pct:
                        earliest = check_date
                        can_fulfill = True
                        break
                if can_fulfill:
                    break

        confidence = min(1.0, len(available) / max(1, 3))  # confidence based on pool depth

        return {
            "can_fulfill": can_fulfill,
            "available_candidates": len(available),
            "candidates": available[:5],
            "gap_roles": [] if can_fulfill else [role],
            "earliest_start": earliest.isoformat(),
            "confidence": round(confidence, 2),
        }

    def _infer_coe_from_demand(self, demand: PipelineDemand) -> str:
        """Attempt to infer COE from skills text or role."""
        text = (demand.skills_required or "").lower()
        if any(w in text for w in ["spark", "snowflake", "dbt", "etl", "airflow", "pipeline"]):
            return "Data Engineering"
        if any(w in text for w in ["aws", "azure", "docker", "kubernetes", "terraform", "cloud"]):
            return "Cloud Systems"
        if any(w in text for w in ["powerbi", "tableau", "analytics", "ml", "machine learning"]):
            return "Analytics & BI"
        if any(w in text for w in ["automation", "monitoring", "infrastructure"]):
            return "TechOps & Automation"
        if any(w in text for w in ["scrum", "agile", "strategy", "stakeholder"]):
            return "Strategy & Consulting"
        return "Unknown"


def _month_offset(base: date, months: int) -> date:
    """Add months to a date, clamping to last day of month."""
    month = base.month + months
    year = base.year + (month - 1) // 12
    month = ((month - 1) % 12) + 1
    day = min(base.day, 28)  # safe clamping
    return date(year, month, day)
