"""
Synthetic Data Generator for JMAN-RMS
--------------------------------------
Generates 7 CSV files that mirror the exact structural defects described
in the project documentation:
  - 1,042 employees (57% with no skill data)
  - 2,052 projects (allocation class ambiguity)
  - 12,400+ allocations (11,798 permanent placeholders, 602 real)
  - 128,000 timesheet rows (all dates = "00:00.0", is_billable = NaN)
  - Skills taxonomy with duplicate COE spellings
  - Employee skills (51.4% of scores = 0)
  - 229 unresourced pipeline demands (free-text skills)

Usage: python generate_raw_data.py [output_dir]
"""
import os
import sys
import csv
import random
from datetime import datetime, timedelta

def generate_synthetic_data(base_path):
    print("=" * 60)
    print("  JMAN-RMS Synthetic Data Generator")
    print("=" * 60)
    
    raw_path = os.path.join(base_path, 'data', 'raw')
    os.makedirs(raw_path, exist_ok=True)
    os.makedirs(os.path.join(base_path, 'data', 'processed'), exist_ok=True)

    random.seed(42)

    # ===== 1. Skills Taxonomy =====
    coe_list = ["Data Engineering", "Cloud Systems", "TechOps & Automation", "Analytics & BI", "Strategy & Consulting"]
    categories = {
        "Data Engineering": ["Pipelines", "Storage", "Processing"],
        "Cloud Systems": ["AWS", "Azure", "DevOps"],
        "TechOps & Automation": ["Automation", "Monitoring", "Infrastructure"],
        "Analytics & BI": ["Reporting", "Data Science", "Modeling"],
        "Strategy & Consulting": ["Delivery", "Design", "Management"]
    }
    subskills = {
        "Pipelines": ["dbt", "Airflow", "ETL Pipelines", "incremental loads"],
        "Storage": ["Snowflake", "PostgreSQL", "Redshift", "Data Lake"],
        "Processing": ["PySpark", "Spark SQL", "Pandas", "Databricks"],
        "AWS": ["S3", "EC2", "Lambda", "Glue"],
        "Azure": ["Synapse", "Data Factory", "Blob Storage"],
        "DevOps": ["Docker", "Kubernetes", "CI/CD"],
        "Automation": ["Python Scripts", "Power Automate", "Bash Shell"],
        "Monitoring": ["Prometheus", "Grafana", "ELK Stack"],
        "Infrastructure": ["Terraform", "Ansible", "CloudFormation"],
        "Reporting": ["PowerBI", "Tableau", "Looker"],
        "Data Science": ["Machine Learning", "Scikit-Learn", "XGBoost", "NLP"],
        "Modeling": ["Dimensional Modeling", "Data Vault", "Statistical Modeling"],
        "Delivery": ["Scrum", "Agile", "SOW text parsing"],
        "Design": ["Solution Architecture", "System Design"],
        "Management": ["Stakeholder Management", "Project Delivery"]
    }

    skills_data = []
    skill_id_counter = 1
    for coe, cats in categories.items():
        for cat in cats:
            for sub in subskills[cat]:
                skills_data.append({
                    "skill_id": f"SKILL_{skill_id_counter:03d}",
                    "coe": coe, "category": cat,
                    "subcategory": sub, "canonical_name": sub
                })
                skill_id_counter += 1

    _write_csv(raw_path, 'skills.csv', skills_data,
               ["skill_id", "coe", "category", "subcategory", "canonical_name"])
    print(f"  [1/7] Skills taxonomy: {len(skills_data)} skills")

    # ===== 2. Employees (1,042) =====
    roles = ["SSE", "SE", "PA", "Enabler", "Sol Con", "Consultant", "Manager", "Director"]
    seniority_bands = ["Junior", "Mid", "Senior", "Lead", "Principal", "Director"]
    manager_ids = [f"EMP_{i:04d}" for i in range(1, 100)]
    # Intentional COE variant chaos
    coe_variants = [
        "Techops & Automation", "TechOps and Automation", "Techops & automation",
        "Data Engineering", "Cloud Systems", "Analytics & BI", "Strategy & Consulting"
    ]

    employees = []
    for i in range(1, 1043):
        status = random.choices(["Active", "Bench", "Resigned"], weights=[0.85, 0.10, 0.05])[0]
        bench_start = ""
        if status == "Bench":
            bench_start = (datetime.now() - timedelta(days=random.randint(1, 60))).strftime('%Y-%m-%d')
        employees.append({
            "employee_id": f"EMP_{i:04d}",
            "location": random.choice(["India", "UK"]),
            "role": random.choice(roles),
            "COE": random.choice(coe_variants),
            "seniority_band": random.choice(seniority_bands),
            "join_date": (datetime.now() - timedelta(days=random.randint(30, 1500))).strftime('%Y-%m-%d'),
            "manager_id": random.choice(manager_ids) if i > 100 else "",
            "status": status,
            "bench_start_date": bench_start,
            "preferred_project_types": random.choice(["Migration", "Greenfield", "Automation", "Analytics", "Support"])
        })
    _write_csv(raw_path, 'employees.csv', employees,
               ["employee_id", "location", "role", "COE", "seniority_band", "join_date",
                "manager_id", "status", "bench_start_date", "preferred_project_types"])
    print(f"  [2/7] Employees: {len(employees)}")

    # ===== 3. Projects (2,052) =====
    projects = []
    for i in range(1, 2053):
        r = random.random()
        if r < 0.15:
            name = f"Placeholder / BAU Operations - PRJ_{i:04d}"
            start, end = "2020-01-01", f"{random.randint(2030,2035)}-12-31"
            status, billing = "Active", "Unbilled"
        elif r < 0.30:
            name = f"Managed Service Support - PRJ_{i:04d}"
            start = (datetime.now() - timedelta(days=random.randint(100,500))).strftime('%Y-%m-%d')
            end = (datetime.now() + timedelta(days=random.randint(100,500))).strftime('%Y-%m-%d')
            status, billing = "Active", "Billable"
        elif r < 0.40:
            name = f"Internal Training / COE Development - PRJ_{i:04d}"
            start = (datetime.now() - timedelta(days=random.randint(50,200))).strftime('%Y-%m-%d')
            end = (datetime.now() + timedelta(days=random.randint(50,100))).strftime('%Y-%m-%d')
            status, billing = "Active", "Unbilled"
        else:
            name = f"Client Delivery - PRJ_{i:04d}"
            start = (datetime.now() - timedelta(days=random.randint(10,100))).strftime('%Y-%m-%d')
            end = (datetime.now() + timedelta(days=random.randint(30,180))).strftime('%Y-%m-%d')
            status = random.choice(["Active", "Completed", "Pipeline"])
            billing = random.choice(["Billable", "Shadow"])
        projects.append({
            "project_id": f"PRJ_{i:04d}",
            "client_id": f"CLT_{random.randint(1,478):03d}",
            "name": name, "start_date": start, "end_date": end,
            "status": status, "tech_coe": random.choice(coe_list),
            "proposition_coe": random.choice(coe_list),
            "billing_type": billing,
            "complexity_score": random.randint(1, 5)
        })
    _write_csv(raw_path, 'projects.csv', projects,
               ["project_id", "client_id", "name", "start_date", "end_date", "status",
                "tech_coe", "proposition_coe", "billing_type", "complexity_score"])
    print(f"  [3/7] Projects: {len(projects)}")

    # ===== 4. Allocations (13,400 total: 11,798 placeholder + 602 real + 1,000 service/internal) =====
    placeholder_projects = [p for p in projects if "Placeholder" in p["name"]]
    client_projects = [p for p in projects if "Client Delivery" in p["name"] and p["status"] == "Active"]
    service_projects = [p for p in projects if "Managed Service" in p["name"] or "Internal" in p["name"]]

    allocations = []
    aid = 1
    for _ in range(11798):
        proj = random.choice(placeholder_projects)
        allocations.append({
            "allocation_id": f"ALL_{aid:06d}", "employee_id": "",
            "project_id": proj["project_id"], "fte_percentage": 100,
            "start_date": proj["start_date"], "end_date": proj["end_date"],
            "resourcing_status": "Proposed"
        }); aid += 1
    for _ in range(602):
        proj = random.choice(client_projects)
        allocations.append({
            "allocation_id": f"ALL_{aid:06d}",
            "employee_id": random.choice(employees)["employee_id"],
            "project_id": proj["project_id"],
            "fte_percentage": random.choice([25, 50, 75, 100]),
            "start_date": proj["start_date"], "end_date": proj["end_date"],
            "resourcing_status": "Confirmed"
        }); aid += 1
    for _ in range(1000):
        proj = random.choice(service_projects)
        allocations.append({
            "allocation_id": f"ALL_{aid:06d}",
            "employee_id": random.choice(employees)["employee_id"],
            "project_id": proj["project_id"],
            "fte_percentage": random.choice([50, 100]),
            "start_date": proj["start_date"], "end_date": proj["end_date"],
            "resourcing_status": "Confirmed"
        }); aid += 1
    _write_csv(raw_path, 'allocations.csv', allocations,
               ["allocation_id", "employee_id", "project_id", "fte_percentage",
                "start_date", "end_date", "resourcing_status"])
    print(f"  [4/7] Allocations: {len(allocations)} ({11798} placeholders, 602 real, 1000 service/internal)")

    # ===== 5. Timesheets (128,000 rows – all dates corrupted) =====
    valid_allocs = [a for a in allocations if a["employee_id"]]
    base_date = datetime(2025, 1, 1)
    timesheets = []
    for _ in range(128000):
        alloc = random.choice(valid_allocs)
        offset = random.randint(0, 364)
        hex_off = hex(offset)[2:]
        timesheets.append({
            "timesheet_id": f"TSK_{alloc['employee_id']}_{alloc['project_id']}_{hex_off}",
            "employee_id": alloc["employee_id"],
            "project_id": alloc["project_id"],
            "hours_logged": random.choice([4.0, 6.0, 7.5, 8.0]),
            "date": "00:00.0",
            "is_billable": "NaN",
            "submitted_on": "NaN"
        })
    _write_csv(raw_path, 'timesheets.csv', timesheets,
               ["timesheet_id", "employee_id", "project_id", "hours_logged",
                "date", "is_billable", "submitted_on"])
    print(f"  [5/7] Timesheets: {len(timesheets)} (all dates='00:00.0', is_billable=NaN)")

    # ===== 6. Employee Skills (448 employees assessed, 594 with zero data) =====
    assessed = random.sample(employees, 448)
    emp_skills = []
    for emp in assessed:
        for sk in random.sample(skills_data, random.randint(3, 8)):
            score = 0 if random.random() < 0.514 else random.randint(1, 5)
            emp_skills.append({
                "employee_id": emp["employee_id"],
                "skill_id": sk["skill_id"],
                "proficiency_score": score,
                "confidence": random.choice(["self-assessed", "manager-validated", "project-demonstrated"])
            })
    _write_csv(raw_path, 'employee_skills.csv', emp_skills,
               ["employee_id", "skill_id", "proficiency_score", "confidence"])
    print(f"  [6/7] Employee skills: {len(emp_skills)} records (594 employees have zero data)")

    # ===== 7. Pipeline Demand (229 unresourced requests with free-text skills) =====
    free_texts = [
        "Need someone strong in Snowflake, incremental loads and PII handling. Python scripting is a plus.",
        "Looking for PySpark and Spark SQL developer with AWS S3 and Glue experience.",
        "DevOps engineer. Docker, Kubernetes, Terraform, AWS EC2/S3. CI/CD automation pipelines.",
        "Analytics lead who knows PowerBI, Tableau, and Dimensional Modeling.",
        "Strategy consultant with Scrum, Agile experience and Stakeholder Management.",
        "Machine Learning engineer with Scikit-Learn, XGBoost, NLP and pandas experience.",
        "Data Engineer: dbt, Airflow, Snowflake, ETL Pipelines.",
        "Infrastructure automation specialist. Terraform, Ansible, Bash Shell and Linux.",
    ]
    pipeline = []
    for i in range(1, 230):
        stage = random.choices(["Proposal", "Negotiation", "Signed/Pre-staffing"], weights=[0.5, 0.3, 0.2])[0]
        prob = {"Proposal": 0.4, "Negotiation": 0.7, "Signed/Pre-staffing": 0.9}[stage]
        pipeline.append({
            "request_id": f"REQ_{i:03d}",
            "client_id": f"CLT_{random.randint(1,478):03d}",
            "role_needed": random.choice(["SSE", "SE", "PA", "Enabler", "Sol Con"]),
            "skills_required": random.choice(free_texts),
            "start_date": (datetime.now() + timedelta(days=random.randint(10, 90))).strftime('%Y-%m-%d'),
            "FTE_pct": random.choice([25, 50, 100]),
            "deal_stage": stage,
            "probability": prob
        })
    _write_csv(raw_path, 'pipeline_demand.csv', pipeline,
               ["request_id", "client_id", "role_needed", "skills_required",
                "start_date", "FTE_pct", "deal_stage", "probability"])
    print(f"  [7/7] Pipeline demand: {len(pipeline)} unresourced requests")

    print("\n" + "=" * 60)
    print(f"  ✅ All 7 datasets generated in: {raw_path}")
    print("=" * 60)


def _write_csv(directory, filename, data, fieldnames):
    path = os.path.join(directory, filename)
    with open(path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(data)


if __name__ == "__main__":
    base = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    generate_synthetic_data(base)
