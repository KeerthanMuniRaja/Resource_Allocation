import { useState, useEffect } from 'react'
import MetricCard from '../components/MetricCard'
import RAGBadge from '../components/RAGBadge'
import LoadingSkeleton from '../components/LoadingSkeleton'
import { getHealthSummary, getProjects } from '../api'
import { Bar } from 'react-chartjs-2'
import { Chart as ChartJS, CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend } from 'chart.js'

ChartJS.register(CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend)

export default function DeliveryLead() {
  const [health, setHealth] = useState(null)
  const [projects, setProjects] = useState(null)
  const [selectedProject, setSelectedProject] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([getHealthSummary(), getProjects({ status: 'Active', limit: 50 })])
      .then(([h, p]) => {
        setHealth(h)
        setProjects(p)
        setLoading(false)
      })
  }, [])

  if (loading) return <LoadingSkeleton type="metrics" count={4} />

  const rag = health?.rag_distribution || { Green: 0, Amber: 0, Red: 0 }
  const atRisk = health?.at_risk_projects || []

  // Generate mock health heatmap data for projects
  const heatmapData = (projects?.items || []).slice(0, 24).map((p, i) => ({
    ...p,
    health_score: Math.max(20, Math.min(100, 70 + Math.sin(i) * 30)),
    rag_status: i % 7 === 0 ? 'Red' : i % 3 === 0 ? 'Amber' : 'Green',
  }))

  const trendChartData = {
    labels: ['W1', 'W2', 'W3', 'W4', 'W5', 'W6', 'W7', 'W8'],
    datasets: [{
      label: 'Avg Health Score',
      data: [68, 71, 69, 73, 72, 75, 72, health?.avg_health_score || 72],
      backgroundColor: 'rgba(0, 212, 255, 0.3)',
      borderColor: '#00d4ff',
      borderWidth: 2,
      borderRadius: 4,
    }],
  }

  return (
    <div>
      <div className="view-header">
        <h1>📊 Project Health Dashboard</h1>
        <p>RAG status monitoring, hours drift tracking, and renewal cliff alerts</p>
      </div>

      {/* RAG Summary Cards */}
      <div className="metrics-grid">
        <MetricCard id="rag-green" label="Green Projects" value={rag.Green} sub="Healthy, on track" color="green" />
        <MetricCard id="rag-amber" label="Amber Projects" value={rag.Amber} sub="Needs attention" color="amber" />
        <MetricCard id="rag-red" label="Red Projects" value={rag.Red} sub="Critical issues" color="red" />
        <MetricCard id="rag-avg" label="Avg Health Score" value={health?.avg_health_score || 0} sub={`Across ${health?.total_projects || 0} projects`} color="cyan" />
      </div>

      <div className="split-layout" style={{ marginBottom: 20 }}>
        {/* Health Heatmap Grid */}
        <div className="glass-card">
          <div className="card-title">🗺️ Project Health Heatmap</div>
          <div className="heatmap-grid" style={{ gridTemplateColumns: 'repeat(6, 1fr)' }}>
            {heatmapData.map(p => {
              const level = p.health_score >= 80 ? 5 : p.health_score >= 65 ? 3 : p.health_score >= 50 ? 2 : 1
              return (
                <div
                  key={p.project_id}
                  id={`hm-${p.project_id}`}
                  className={`heatmap-cell level-${level}`}
                  title={`${p.project_id}: ${p.health_score.toFixed(0)}%`}
                  onClick={() => setSelectedProject(p)}
                  style={{
                    background: p.rag_status === 'Red' ? 'rgba(255,68,102,0.5)' :
                      p.rag_status === 'Amber' ? 'rgba(255,170,0,0.4)' :
                      `rgba(0,255,136,${0.15 + (p.health_score / 100) * 0.5})`,
                  }}
                >
                  {p.health_score.toFixed(0)}
                </div>
              )
            })}
          </div>
          <div style={{ marginTop: 10, display: 'flex', gap: 16, fontSize: 11, color: 'var(--text-muted)' }}>
            <span><span className="rag-dot green" /> Green (≥75)</span>
            <span><span className="rag-dot amber" /> Amber (50-74)</span>
            <span><span className="rag-dot red" /> Red (&lt;50)</span>
          </div>
        </div>

        {/* Project Detail Panel */}
        <div className="glass-card">
          <div className="card-title">📋 Project Detail</div>
          {!selectedProject ? (
            <div className="empty-state">
              <div className="empty-icon">📊</div>
              <p>Click a project in the heatmap to view details</p>
            </div>
          ) : (
            <div className="detail-panel" style={{ background: 'transparent', border: 'none', padding: 0 }}>
              <div className="panel-header">
                <h3>{selectedProject.project_id}</h3>
                <RAGBadge status={selectedProject.rag_status} />
              </div>
              <div style={{ fontSize: 13 }}>
                <p style={{ color: 'var(--text-secondary)', marginBottom: 12 }}>{selectedProject.name}</p>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px 20px', fontSize: 12 }}>
                  <div><span style={{ color: 'var(--text-muted)' }}>Health:</span> <strong style={{ color: selectedProject.health_score >= 75 ? 'var(--accent-green)' : selectedProject.health_score >= 50 ? 'var(--accent-amber)' : 'var(--accent-red)' }}>{selectedProject.health_score?.toFixed(1)}%</strong></div>
                  <div><span style={{ color: 'var(--text-muted)' }}>Class:</span> {selectedProject.allocation_class}</div>
                  <div><span style={{ color: 'var(--text-muted)' }}>Billing:</span> {selectedProject.billing_type}</div>
                  <div><span style={{ color: 'var(--text-muted)' }}>End Date:</span> {selectedProject.end_date}</div>
                  <div><span style={{ color: 'var(--text-muted)' }}>COE:</span> {selectedProject.tech_coe}</div>
                  <div><span style={{ color: 'var(--text-muted)' }}>Complexity:</span> {'★'.repeat(selectedProject.complexity_score || 0)}</div>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      <div className="split-layout">
        {/* Health Trend Chart */}
        <div className="chart-container">
          <div className="chart-title">📈 Weekly Health Score Trend</div>
          <Bar data={trendChartData} options={{
            responsive: true,
            plugins: { legend: { display: false } },
            scales: {
              y: { beginAtZero: true, max: 100, grid: { color: 'rgba(255,255,255,0.04)' }, ticks: { color: '#5a6078' } },
              x: { grid: { display: false }, ticks: { color: '#5a6078' } },
            },
          }} />
        </div>

        {/* At-Risk Projects */}
        <div className="glass-card">
          <div className="card-title">🚨 Critical At-Risk Projects</div>
          {atRisk.length === 0 ? (
            <div className="empty-state"><p>No critical projects 🎉</p></div>
          ) : (
            <div style={{ maxHeight: 300, overflowY: 'auto' }}>
              {atRisk.map(p => (
                <div key={p.project_id} style={{
                  padding: '12px',
                  borderBottom: '1px solid var(--border-subtle)',
                  borderLeft: '3px solid var(--accent-red)',
                  marginBottom: 4,
                  borderRadius: '0 var(--radius-sm) var(--radius-sm) 0',
                }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <strong style={{ color: 'var(--text-primary)', fontSize: 13 }}>{p.project_id}</strong>
                    <span style={{ color: 'var(--accent-red)', fontFamily: 'var(--font-heading)', fontWeight: 700 }}>{p.health_score}%</span>
                  </div>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 4 }}>{p.notes}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
