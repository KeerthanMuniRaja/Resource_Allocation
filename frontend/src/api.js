/**
 * JMAN-RMS API Client
 * Handles all backend communication with fallback demo data for offline mode.
 */

const API_BASE = '/api';

async function apiFetch(path, options = {}) {
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      headers: { 'Content-Type': 'application/json', ...options.headers },
      ...options,
    });
    if (!res.ok) throw new Error(`API ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn(`API unavailable (${path}), using demo data:`, err.message);
    return null;
  }
}

// ── Data endpoints ──
export async function getOverviewStats() {
  return (await apiFetch('/data/stats/overview')) || DEMO.overview;
}

export async function getEmployees(params = {}) {
  const qs = new URLSearchParams(params).toString();
  return (await apiFetch(`/data/employees?${qs}`)) || DEMO.employees;
}

export async function getEmployee(id) {
  return (await apiFetch(`/data/employees/${id}`)) || DEMO.employeeDetail;
}

export async function getProjects(params = {}) {
  const qs = new URLSearchParams(params).toString();
  return (await apiFetch(`/data/projects?${qs}`)) || DEMO.projects;
}

export async function getPipeline(params = {}) {
  const qs = new URLSearchParams(params).toString();
  return (await apiFetch(`/data/pipeline?${qs}`)) || DEMO.pipeline;
}

export async function getScorecard() {
  return (await apiFetch('/data/scorecard')) || DEMO.scorecard;
}

export async function runETL() {
  return await apiFetch('/data/etl/run', { method: 'POST' });
}

// ── AI endpoints ──
export async function parseSkills(text) {
  return (await apiFetch('/ai/skills/parse', {
    method: 'POST', body: JSON.stringify({ text }),
  })) || { parsed_skills: [] };
}

export async function getRecommendations(requestId) {
  return (await apiFetch(`/ai/recommend/${requestId}`)) || DEMO.recommendations;
}

export async function submitFeedback(recId, action, reason, performedBy) {
  return await apiFetch(`/ai/recommend/${recId}/feedback`, {
    method: 'POST',
    body: JSON.stringify({ action, reason, performed_by: performedBy }),
  });
}

export async function getAuditLog() {
  return (await apiFetch('/ai/audit-log')) || DEMO.auditLog;
}

export async function getForecast(months = 6) {
  return (await apiFetch(`/ai/forecast?months=${months}`)) || DEMO.forecast;
}

export async function capacityCheck(data) {
  return (await apiFetch('/ai/forecast/capacity-check', {
    method: 'POST', body: JSON.stringify(data),
  })) || DEMO.capacityResult;
}

export async function computeHealth() {
  return await apiFetch('/ai/health/compute', { method: 'POST' });
}

export async function getHealthSummary() {
  return (await apiFetch('/ai/health/summary')) || DEMO.healthSummary;
}

// ══════════════════════════════════════════════════════════════
// DEMO / FALLBACK DATA
// ══════════════════════════════════════════════════════════════
const DEMO = {
  overview: {
    employees: { total: 1042, active: 886, bench: 104, resigned: 52 },
    projects: { total: 2052, active: 847 },
    allocations: { total: 13400, real: 1602, placeholder: 11798 },
    pipeline: { total: 229, unresourced: 229 },
  },

  employees: {
    total: 1042,
    items: Array.from({ length: 20 }, (_, i) => ({
      employee_id: `EMP_${String(i + 1).padStart(4, '0')}`,
      location: i % 3 === 0 ? 'UK' : 'India',
      role: ['SSE', 'SE', 'PA', 'Enabler', 'Sol Con', 'Consultant'][i % 6],
      coe: ['Data Engineering', 'Cloud Systems', 'TechOps & Automation', 'Analytics & BI', 'Strategy & Consulting'][i % 5],
      seniority_band: ['Junior', 'Mid', 'Senior', 'Lead', 'Principal'][i % 5],
      status: i % 8 === 0 ? 'Bench' : 'Active',
      bench_start_date: i % 8 === 0 ? '2025-06-01' : null,
    })),
  },

  employeeDetail: {
    employee_id: 'EMP_0001',
    location: 'India',
    role: 'SSE',
    coe: 'Data Engineering',
    seniority_band: 'Senior',
    status: 'Active',
    preferred_project_types: 'Migration',
    skills: [
      { skill_id: 'SKILL_001', proficiency_score: 4, confidence: 'manager-validated', is_assessed: true },
      { skill_id: 'SKILL_003', proficiency_score: 3, confidence: 'self-assessed', is_assessed: true },
      { skill_id: 'SKILL_009', proficiency_score: 5, confidence: 'project-demonstrated', is_assessed: true },
      { skill_id: 'SKILL_011', proficiency_score: 2, confidence: 'self-assessed', is_assessed: true },
      { skill_id: 'SKILL_015', proficiency_score: 0, confidence: 'self-assessed', is_assessed: false },
    ],
    allocations: [
      { allocation_id: 'ALL_000001', project_id: 'PRJ_0421', fte_percentage: 75, start_date: '2025-04-01', end_date: '2025-09-30', resourcing_status: 'Confirmed' },
      { allocation_id: 'ALL_000002', project_id: 'PRJ_0108', fte_percentage: 25, start_date: '2025-05-15', end_date: '2025-08-15', resourcing_status: 'Confirmed' },
    ],
  },

  projects: {
    total: 2052,
    items: Array.from({ length: 15 }, (_, i) => ({
      project_id: `PRJ_${String(i + 1).padStart(4, '0')}`,
      client_id: `CLT_${String((i * 7) % 478 + 1).padStart(3, '0')}`,
      name: [
        'Client Delivery - Data Lake Migration',
        'Managed Service Support - Cloud Ops',
        'Internal Training / COE Development',
        'Client Delivery - BI Dashboard',
        'Placeholder / BAU Operations',
      ][i % 5],
      start_date: '2025-03-01',
      end_date: i % 5 === 4 ? '2032-12-31' : '2025-12-01',
      status: i % 5 === 4 ? 'Active' : ['Active', 'Active', 'Completed', 'Pipeline'][i % 4],
      tech_coe: ['Data Engineering', 'Cloud Systems', 'Analytics & BI'][i % 3],
      billing_type: i % 5 === 4 ? 'Unbilled' : ['Billable', 'Shadow', 'Billable'][i % 3],
      allocation_class: ['PROJECT', 'MANAGED_SERVICE', 'INTERNAL', 'PROJECT', 'PERMANENT'][i % 5],
      complexity_score: (i % 5) + 1,
    })),
  },

  pipeline: {
    total: 229,
    items: Array.from({ length: 15 }, (_, i) => ({
      request_id: `REQ_${String(i + 1).padStart(3, '0')}`,
      client_id: `CLT_${String((i * 13) % 478 + 1).padStart(3, '0')}`,
      role_needed: ['SSE', 'SE', 'PA', 'Enabler', 'Sol Con'][i % 5],
      skills_required: [
        'Need PySpark and Spark SQL developer with AWS S3 experience.',
        'DevOps engineer. Docker, Kubernetes, Terraform.',
        'Analytics lead: PowerBI, Tableau, Dimensional Modeling.',
        'Data Engineer: dbt, Airflow, Snowflake, ETL Pipelines.',
        'ML engineer: Scikit-Learn, XGBoost, NLP, pandas.',
      ][i % 5],
      start_date: '2025-08-15',
      fte_pct: [100, 50, 100, 25, 75][i % 5],
      deal_stage: ['Proposal', 'Negotiation', 'Signed/Pre-staffing'][i % 3],
      probability: [0.4, 0.7, 0.9][i % 3],
      status: 'Unresourced',
    })),
  },

  recommendations: {
    request_id: 'REQ_001',
    recommendations: Array.from({ length: 5 }, (_, i) => ({
      employee_id: `EMP_${String(200 + i).padStart(4, '0')}`,
      employee_name: `${['SSE', 'SE', 'PA', 'Sol Con', 'Enabler'][i]} - ${['Senior', 'Mid', 'Lead', 'Senior', 'Junior'][i]}`,
      location: i % 2 === 0 ? 'India' : 'UK',
      coe: 'Data Engineering',
      seniority_band: ['Senior', 'Mid', 'Lead', 'Senior', 'Junior'][i],
      status: i === 2 ? 'Bench' : 'Active',
      total: [87.5, 74.2, 68.9, 55.3, 42.1][i],
      skill_match: [92, 80, 75, 60, 45][i],
      availability: [100, 75, 50, 100, 100][i],
      seniority_match: i < 3,
      historical: [85, 70, 90, 50, 30][i],
      adjacency: [60, 55, 40, 30, 20][i],
      rank: i + 1,
    })),
  },

  auditLog: Array.from({ length: 8 }, (_, i) => ({
    id: i + 1,
    recommendation_id: i + 100,
    action: i % 3 === 0 ? 'reject' : 'accept',
    reason: i % 3 === 0 ? 'Client prefers UK-based resource' : null,
    performed_by: 'RM Lead',
    created_at: new Date(Date.now() - i * 3600000).toISOString(),
  })),

  forecast: {
    months: Array.from({ length: 6 }, (_, i) => {
      const d = new Date(); d.setMonth(d.getMonth() + i);
      return {
        month: `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`,
        demand_total: [12.5, 18.3, 22.1, 15.7, 10.2, 8.9][i],
        supply_total: [15, 14, 12, 16, 18, 20][i],
        gap: [2.5, -4.3, -10.1, 0.3, 7.8, 11.1][i],
        demand_by_coe: {
          'Data Engineering': [5.2, 7.1, 9.3, 6.0, 4.1, 3.5][i],
          'Cloud Systems': [3.1, 5.2, 6.4, 4.2, 2.8, 2.1][i],
          'Analytics & BI': [2.5, 3.5, 4.0, 3.1, 1.9, 1.8][i],
          'TechOps & Automation': [1.2, 1.5, 1.8, 1.4, 1.0, 1.0][i],
          'Strategy & Consulting': [0.5, 1.0, 0.6, 1.0, 0.4, 0.5][i],
        },
        supply_expiring: [8, 7, 5, 9, 11, 13][i],
        supply_bench: [7, 7, 7, 7, 7, 7][i],
      };
    }),
    summary: {
      total_demand_fte: 87.7,
      total_supply_fte: 95,
      overall_gap: 7.3,
      critical_coes: ['Data Engineering', 'Cloud Systems'],
    },
  },

  capacityResult: {
    can_fulfill: true,
    available_candidates: 3,
    candidates: [
      { employee_id: 'EMP_0204', free_fte: 100, seniority: 'Senior', status: 'Bench' },
      { employee_id: 'EMP_0512', free_fte: 50, seniority: 'Mid', status: 'Active' },
      { employee_id: 'EMP_0087', free_fte: 75, seniority: 'Lead', status: 'Active' },
    ],
    gap_roles: [],
    earliest_start: '2025-08-01',
    confidence: 0.75,
  },

  healthSummary: {
    total_projects: 124,
    rag_distribution: { Green: 78, Amber: 32, Red: 14 },
    avg_health_score: 72.4,
    at_risk_projects: [
      { project_id: 'PRJ_0087', health_score: 35.2, rag_status: 'Red', notes: 'Hours drift: -42.5%; Renewal cliff: ends 2025-07-15' },
      { project_id: 'PRJ_0234', health_score: 28.9, rag_status: 'Red', notes: '3 shadow resources; 65% allocations still Proposed' },
      { project_id: 'PRJ_0411', health_score: 44.1, rag_status: 'Red', notes: 'Hours drift: +38.2%; Renewal cliff: ends 2025-07-22' },
    ],
  },

  scorecard: [
    { dataset_name: 'employees', metric_name: 'COE_variant_count', before_value: 7, after_value: 5, improvement_pct: 28.6 },
    { dataset_name: 'allocations', metric_name: 'permanent_placeholders', before_value: 11798, after_value: 11798, improvement_pct: 0 },
    { dataset_name: 'allocations', metric_name: 'real_project_allocations', before_value: 0, after_value: 1602, improvement_pct: 100 },
    { dataset_name: 'timesheets', metric_name: 'corrupt_dates_before', before_value: 128000, after_value: 0, improvement_pct: 100 },
    { dataset_name: 'timesheets', metric_name: 'dates_recovered', before_value: 0, after_value: 128000, improvement_pct: 100 },
    { dataset_name: 'timesheets', metric_name: 'billable_flags_derived', before_value: 0, after_value: 128000, improvement_pct: 100 },
    { dataset_name: 'employee_skills', metric_name: 'zero_scores_before', before_value: 1180, after_value: 1180, improvement_pct: 0 },
    { dataset_name: 'employee_skills', metric_name: 'reclassified_as_not_assessed', before_value: 0, after_value: 740, improvement_pct: 100 },
    { dataset_name: 'employee_skills', metric_name: 'employees_without_skill_data', before_value: 594, after_value: 594, improvement_pct: 0 },
  ],
};
