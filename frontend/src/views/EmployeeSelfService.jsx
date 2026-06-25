import { useState, useEffect } from 'react'
import MetricCard from '../components/MetricCard'
import LoadingSkeleton from '../components/LoadingSkeleton'
import RAGBadge from '../components/RAGBadge'
import DataTable from '../components/DataTable'
import { getEmployees, getEmployee, getPipeline } from '../api'
import { Bar } from 'react-chartjs-2'
import { Chart as ChartJS, CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend } from 'chart.js'

ChartJS.register(CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend)

export default function EmployeeSelfService() {
  const [employees, setEmployees] = useState([])
  const [selectedId, setSelectedId] = useState('')
  const [employeeDetail, setEmployeeDetail] = useState(null)
  const [pipeline, setPipeline] = useState(null)
  const [loadingList, setLoadingList] = useState(true)
  const [loadingDetail, setLoadingDetail] = useState(false)

  useEffect(() => {
    // Load initial list of employees and pipeline (to compute skill gaps)
    Promise.all([getEmployees({ limit: 100 }), getPipeline()])
      .then(([empData, pipeData]) => {
        const items = empData?.items || []
        setEmployees(items)
        setPipeline(pipeData)
        setLoadingList(false)

        // Select first employee by default if available
        if (items.length > 0) {
          setSelectedId(items[0].employee_id)
          loadEmployeeDetail(items[0].employee_id)
        }
      })
      .catch(err => {
        console.error('Error loading initial data', err)
        setLoadingList(false)
      })
  }, [])

  const loadEmployeeDetail = async (id) => {
    setLoadingDetail(true)
    try {
      const detail = await getEmployee(id)
      setEmployeeDetail(detail)
    } catch (err) {
      console.error('Error loading employee detail', err)
    } finally {
      setLoadingDetail(false)
    }
  }

  const handleSelectEmployee = (e) => {
    const id = e.target.value
    setSelectedId(id)
    loadEmployeeDetail(id)
  }

  // Calculate skill gaps
  const getSkillGaps = () => {
    if (!employeeDetail || !pipeline) return []
    // Get all skills the employee already has (score > 0)
    const empSkillIds = new Set(
      (employeeDetail.skills || [])
        .filter(s => s.proficiency_score > 0)
        .map(s => s.skill_id)
    )

    // Collect skills required by pipeline requests in the employee's COE
    const coeDemands = (pipeline.items || []).filter(
      d => d.role_needed === employeeDetail.role || d.coe === employeeDetail.coe
    )

    const skillCounts = {}
    coeDemands.forEach(demand => {
      // Assuming skills_required is a comma-separated list of skills
      const skills = demand.skills_required
        ? demand.skills_required.split(',').map(s => s.trim())
        : []
      skills.forEach(skill => {
        if (skill && !empSkillIds.has(skill)) {
          skillCounts[skill] = (skillCounts[skill] || 0) + 1
        }
      })
    })

    // Sort by count/demand frequency
    return Object.entries(skillCounts)
      .map(([name, count]) => ({ skill_name: name, demand_count: count }))
      .sort((a, b) => b.demand_count - a.demand_count)
      .slice(0, 5) // Top 5 gaps
  }

  if (loadingList) {
    return (
      <div style={{ padding: '24px' }}>
        <LoadingSkeleton type="metrics" count={1} />
        <div style={{ marginTop: '20px' }}>
          <LoadingSkeleton type="table" count={5} />
        </div>
      </div>
    )
  }

  // Chart configuration
  const chartData = {
    labels: (employeeDetail?.skills || []).map(s => s.skill_id),
    datasets: [
      {
        label: 'Proficiency Score (0-5)',
        data: (employeeDetail?.skills || []).map(s => s.proficiency_score),
        backgroundColor: 'rgba(0, 212, 255, 0.4)',
        borderColor: '#00d4ff',
        borderWidth: 2,
        borderRadius: 4,
      },
    ],
  }

  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    scales: {
      y: {
        min: 0,
        max: 5,
        grid: { color: 'rgba(255, 255, 255, 0.05)' },
        ticks: { color: 'var(--text-secondary)' },
      },
      x: {
        grid: { display: false },
        ticks: { color: 'var(--text-secondary)', font: { size: 10 } },
      },
    },
    plugins: {
      legend: { display: false },
    },
  }

  const skillGaps = getSkillGaps()

  return (
    <div>
      <div className="view-header">
        <h1>👤 Employee Self-Service</h1>
        <p>My skills inventory, active allocations, and career progression recommendations</p>
      </div>

      {/* Select Selector bar */}
      <div className="glass-card" style={{ marginBottom: 20, display: 'flex', alignItems: 'center', gap: 16, padding: '16px 20px' }}>
        <div className="form-group" style={{ margin: 0, flex: 1, maxWidth: 400 }}>
          <label className="form-label">Search / Select Employee</label>
          <select className="form-select" id="employee-selector" value={selectedId} onChange={handleSelectEmployee}>
            {employees.map(emp => (
              <option key={emp.employee_id} value={emp.employee_id}>
                {emp.employee_id} - {emp.coe} ({emp.role})
              </option>
            ))}
          </select>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 18 }}>
          <span className="badge badge-purple">Active Status</span>
          <span className="badge badge-cyan">{employeeDetail?.location || 'Location'}</span>
        </div>
      </div>

      {loadingDetail || !employeeDetail ? (
        <LoadingSkeleton type="metrics" count={3} />
      ) : (
        <div className="split-layout">
          {/* Left panel: Info & Skill Gaps */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
            {/* Profile Info */}
            <div className="glass-card">
              <div className="card-title">📋 Professional Profile</div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px 12px', fontSize: 13, color: 'var(--text-secondary)' }}>
                <div>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>EMPLOYEE ID</div>
                  <div style={{ color: 'var(--text-primary)', fontWeight: 600, fontSize: 14 }}>{employeeDetail.employee_id}</div>
                </div>
                <div>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>LOCATION</div>
                  <div style={{ color: 'var(--text-primary)', fontWeight: 600 }}>{employeeDetail.location}</div>
                </div>
                <div>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>ROLE / DESIGNATION</div>
                  <div style={{ color: 'var(--text-primary)', fontWeight: 600 }}>{employeeDetail.role}</div>
                </div>
                <div>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>COE</div>
                  <div style={{ color: 'var(--text-primary)', fontWeight: 600 }}>{employeeDetail.coe}</div>
                </div>
                <div>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>SENIORITY BAND</div>
                  <div style={{ color: 'var(--text-primary)', fontWeight: 600 }}>{employeeDetail.seniority_band}</div>
                </div>
                <div>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>STATUS</div>
                  <div>
                    <span className={`badge ${employeeDetail.status === 'Bench' ? 'badge-amber' : 'badge-green'}`}>
                      {employeeDetail.status}
                    </span>
                  </div>
                </div>
              </div>
            </div>

            {/* Skill Gap suggestions */}
            <div className="glass-card">
              <div className="card-title">💡 In-demand Skill Gaps in {employeeDetail.coe}</div>
              {skillGaps.length === 0 ? (
                <div className="empty-state">
                  <div className="empty-icon">🎉</div>
                  <p style={{ fontSize: 13 }}>No major skill gaps identified! You are fully aligned with current pipeline demands.</p>
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                  <p style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                    We detected these in-demand skills inside the pipeline for your COE that you haven't listed. Consider training or adding them to your profile:
                  </p>
                  {skillGaps.map((gap, idx) => (
                    <div
                      key={idx}
                      id={`skill-gap-${idx}`}
                      style={{
                        padding: '10px 14px',
                        background: 'rgba(255, 255, 255, 0.02)',
                        border: '1px solid var(--border-subtle)',
                        borderRadius: 'var(--radius-sm)',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                      }}
                    >
                      <span style={{ fontWeight: 600, color: 'var(--accent-cyan)' }}>{gap.skill_name}</span>
                      <span className="badge badge-purple">{gap.demand_count} Pipeline Deals</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Right panel: Skills Chart & Current Allocations */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
            {/* Skills Radar / Bar Chart */}
            <div className="glass-card">
              <div className="card-title">📊 Skill Proficiencies & Assessment</div>
              <div style={{ height: 200, position: 'relative', marginBottom: 16 }}>
                <Bar data={chartData} options={chartOptions} />
              </div>
              <div style={{ maxHeight: 180, overflowY: 'auto' }}>
                <DataTable
                  idField="skill_id"
                  columns={[
                    { key: 'skill_id', header: 'Skill ID' },
                    { key: 'proficiency_score', header: 'Score', style: { width: '80px', textAlign: 'center' }, cellStyle: { textAlign: 'center', fontWeight: 'bold' } },
                    {
                      key: 'confidence',
                      header: 'Confidence Badge',
                      render: (val, row) => {
                        const styleMap = {
                          'manager-validated': 'badge-green',
                          'project-demonstrated': 'badge-cyan',
                          'self-assessed': 'badge-amber',
                        }
                        const badgeClass = styleMap[val] || 'badge-purple'
                        return (
                          <span className={`badge ${badgeClass}`}>
                            {val || (row.is_assessed ? 'assessed' : 'not-assessed')}
                          </span>
                        )
                      },
                    },
                  ]}
                  data={employeeDetail.skills || []}
                />
              </div>
            </div>

            {/* Current Allocations */}
            <div className="glass-card">
              <div className="card-title">📅 Current Allocations</div>
              <DataTable
                idField="allocation_id"
                columns={[
                  { key: 'project_id', header: 'Project ID', style: { fontWeight: 500 } },
                  { key: 'fte_percentage', header: 'FTE %', render: val => `${val}%` },
                  { key: 'start_date', header: 'Start Date' },
                  { key: 'end_date', header: 'End Date' },
                  {
                    key: 'resourcing_status',
                    header: 'Status',
                    render: val => <span className={`badge ${val === 'Confirmed' ? 'badge-green' : 'badge-amber'}`}>{val}</span>,
                  },
                ]}
                data={employeeDetail.allocations || []}
                emptyMessage="No active project allocations found."
              />
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
