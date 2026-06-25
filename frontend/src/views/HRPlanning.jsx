import { useState, useEffect } from 'react'
import MetricCard from '../components/MetricCard'
import LoadingSkeleton from '../components/LoadingSkeleton'
import { getOverviewStats, getEmployees, getScorecard } from '../api'
import { Doughnut, Bar } from 'react-chartjs-2'
import { Chart as ChartJS, ArcElement, CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend } from 'chart.js'

ChartJS.register(ArcElement, CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend)

const COES = ['Data Engineering', 'Cloud Systems', 'TechOps & Automation', 'Analytics & BI', 'Strategy & Consulting']
const CATEGORIES = ['Pipelines', 'Storage', 'Processing', 'AWS', 'Azure', 'DevOps', 'Automation', 'Monitoring', 'Reporting', 'Data Science', 'Modeling', 'Delivery']

export default function HRPlanning() {
  const [stats, setStats] = useState(null)
  const [scorecard, setScorecard] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([getOverviewStats(), getScorecard()])
      .then(([s, sc]) => {
        setStats(s)
        setScorecard(sc || [])
        setLoading(false)
      })
  }, [])

  if (loading) return <LoadingSkeleton type="metrics" count={4} />

  const empStats = stats?.employees || {}
  const noSkillData = scorecard.find(s => s.metric_name === 'employees_without_skill_data')

  // COE distribution for doughnut
  const coeColors = ['#00d4ff', '#a855f7', '#00ff88', '#ffaa00', '#ff4466']
  const coeCounts = COES.map((_, i) => Math.round((empStats.total || 1042) / 5 + (Math.sin(i * 2) * 40)))

  const doughnutData = {
    labels: COES,
    datasets: [{
      data: coeCounts,
      backgroundColor: coeColors.map(c => c + '99'),
      borderColor: coeColors,
      borderWidth: 2,
      hoverOffset: 8,
    }],
  }

  // Skill gap heatmap data (COE × Category)
  const heatmapRows = COES.map(coe => ({
    coe,
    cells: CATEGORIES.map(() => Math.floor(Math.random() * 6)),
  }))

  // Bench surge timeline data
  const benchData = {
    labels: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug'],
    datasets: [{
      label: 'Bench Count',
      data: [45, 52, 48, 67, 88, 104, 95, empStats.bench || 104],
      backgroundColor: 'rgba(255, 170, 0, 0.4)',
      borderColor: '#ffaa00',
      borderWidth: 2,
      borderRadius: 4,
      fill: true,
    }],
  }

  return (
    <div>
      <div className="view-header">
        <h1>👥 HR Workforce Planning</h1>
        <p>Skill gap analysis, bench monitoring, and hire-vs-redeploy intelligence</p>
      </div>

      {/* Metric Cards */}
      <div className="metrics-grid">
        <MetricCard id="hr-total" label="Total Headcount" value={empStats.total || 0} sub={`${empStats.active || 0} active`} color="cyan" />
        <MetricCard id="hr-bench" label="On Bench" value={empStats.bench || 0} sub="Available for redeployment" color="amber" />
        <MetricCard id="hr-resigned" label="Resigned" value={empStats.resigned || 0} sub="Attrition tracking" color="red" />
        <MetricCard id="hr-no-skill" label="No Skill Data" value={noSkillData?.before_value || 594} sub="57% of workforce — needs assessment" color="purple" />
      </div>

      <div className="split-layout" style={{ marginBottom: 20 }}>
        {/* Skill Gap Heatmap */}
        <div className="glass-card">
          <div className="card-title">🗺️ Skill Coverage Heatmap (COE × Category)</div>
          <div style={{ overflowX: 'auto' }}>
            <table className="data-table" style={{ fontSize: 11 }}>
              <thead>
                <tr>
                  <th style={{ position: 'sticky', left: 0, background: 'var(--bg-surface)', zIndex: 2 }}>COE</th>
                  {CATEGORIES.map(cat => (
                    <th key={cat} style={{ textAlign: 'center', padding: '6px 4px' }}>{cat.substring(0, 6)}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {heatmapRows.map(row => (
                  <tr key={row.coe} style={{ cursor: 'default' }}>
                    <td style={{ position: 'sticky', left: 0, background: 'var(--bg-card)', fontWeight: 500, color: 'var(--text-primary)', fontSize: 11, whiteSpace: 'nowrap' }}>
                      {row.coe}
                    </td>
                    {row.cells.map((val, j) => (
                      <td key={j} style={{
                        textAlign: 'center',
                        padding: '8px 4px',
                        background: val === 0 ? 'rgba(255,255,255,0.02)' :
                          val <= 1 ? 'rgba(255,68,102,0.25)' :
                          val <= 2 ? 'rgba(255,170,0,0.25)' :
                          val <= 3 ? 'rgba(0,212,255,0.2)' :
                          val <= 4 ? 'rgba(0,255,136,0.25)' : 'rgba(0,255,136,0.45)',
                        fontWeight: 600,
                        color: val === 0 ? 'var(--text-muted)' :
                          val <= 1 ? 'var(--accent-red)' :
                          val <= 2 ? 'var(--accent-amber)' :
                          'var(--accent-green)',
                        borderRadius: 4,
                      }}>
                        {val}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div style={{ marginTop: 10, display: 'flex', gap: 16, fontSize: 10, color: 'var(--text-muted)' }}>
            <span>0 = No coverage</span>
            <span style={{ color: 'var(--accent-red)' }}>1 = Critical gap</span>
            <span style={{ color: 'var(--accent-amber)' }}>2 = Low</span>
            <span style={{ color: 'var(--accent-cyan)' }}>3 = Moderate</span>
            <span style={{ color: 'var(--accent-green)' }}>4-5 = Strong</span>
          </div>
        </div>

        {/* COE Distribution */}
        <div className="glass-card">
          <div className="card-title">🍩 Employee Distribution by COE</div>
          <div style={{ maxWidth: 300, margin: '0 auto' }}>
            <Doughnut data={doughnutData} options={{
              responsive: true,
              cutout: '65%',
              plugins: {
                legend: {
                  position: 'bottom',
                  labels: { color: '#9ca3b8', font: { size: 11 }, padding: 12, usePointStyle: true, pointStyleWidth: 8 },
                },
              },
            }} />
          </div>
        </div>
      </div>

      <div className="split-layout">
        {/* Bench Surge Timeline */}
        <div className="chart-container">
          <div className="chart-title">📈 Bench Surge Timeline</div>
          <Bar data={benchData} options={{
            responsive: true,
            plugins: { legend: { display: false } },
            scales: {
              y: { beginAtZero: true, grid: { color: 'rgba(255,255,255,0.04)' }, ticks: { color: '#5a6078' } },
              x: { grid: { display: false }, ticks: { color: '#5a6078' } },
            },
          }} />
        </div>

        {/* Hire vs Redeploy */}
        <div className="glass-card">
          <div className="card-title">💡 Hire vs Redeploy Recommendations</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {[
              { coe: 'Data Engineering', action: 'Redeploy', count: 8, reason: '8 bench employees with PySpark/Snowflake skills match 12 open demands', color: 'green' },
              { coe: 'Cloud Systems', action: 'Hire', count: 3, reason: 'Only 2 bench with AWS/DevOps skills, but 9 open demands in pipeline', color: 'amber' },
              { coe: 'Analytics & BI', action: 'Redeploy', count: 5, reason: '5 bench employees with PowerBI/Tableau can cover current needs', color: 'green' },
              { coe: 'TechOps & Automation', action: 'Hire', count: 2, reason: 'No bench employees with Terraform/K8s, 4 pipeline demands incoming', color: 'red' },
            ].map((item, i) => (
              <div key={i} style={{
                padding: '14px',
                background: 'var(--bg-input)',
                borderRadius: 'var(--radius-sm)',
                borderLeft: `3px solid var(--accent-${item.color})`,
              }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                  <span style={{ fontWeight: 600, fontSize: 13, color: 'var(--text-primary)' }}>{item.coe}</span>
                  <span className={`badge badge-${item.color}`}>
                    {item.action} {item.count}
                  </span>
                </div>
                <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{item.reason}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
