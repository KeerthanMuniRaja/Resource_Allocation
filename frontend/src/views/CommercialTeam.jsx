import { useState, useEffect } from 'react'
import MetricCard from '../components/MetricCard'
import LoadingSkeleton from '../components/LoadingSkeleton'
import { getForecast, capacityCheck } from '../api'
import { Bar } from 'react-chartjs-2'
import { Chart as ChartJS, CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend } from 'chart.js'

ChartJS.register(CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend)

export default function CommercialTeam() {
  const [forecast, setForecast] = useState(null)
  const [loading, setLoading] = useState(true)
  const [checkResult, setCheckResult] = useState(null)
  const [checking, setChecking] = useState(false)
  const [form, setForm] = useState({
    coe: 'Data Engineering',
    role: 'SSE',
    fte_pct: 100,
    start_date: new Date(Date.now() + 30 * 86400000).toISOString().split('T')[0],
  })

  useEffect(() => {
    getForecast(6).then(f => { setForecast(f); setLoading(false) })
  }, [])

  const handleCheck = async () => {
    setChecking(true)
    setCheckResult(null)
    const result = await capacityCheck(form)
    setCheckResult(result)
    setChecking(false)
  }

  if (loading) return <LoadingSkeleton type="metrics" count={4} />

  const months = forecast?.months || []
  const summary = forecast?.summary || {}

  const demandSupplyChart = {
    labels: months.map(m => m.month),
    datasets: [
      {
        label: 'Demand (FTE)',
        data: months.map(m => m.demand_total),
        backgroundColor: 'rgba(255, 170, 0, 0.6)',
        borderColor: '#ffaa00',
        borderWidth: 1,
        borderRadius: 4,
      },
      {
        label: 'Supply (FTE)',
        data: months.map(m => m.supply_total),
        backgroundColor: 'rgba(0, 212, 255, 0.5)',
        borderColor: '#00d4ff',
        borderWidth: 1,
        borderRadius: 4,
      },
    ],
  }

  const gapChart = {
    labels: months.map(m => m.month),
    datasets: [{
      label: 'Gap (+ surplus / - shortfall)',
      data: months.map(m => m.gap),
      backgroundColor: months.map(m => m.gap >= 0 ? 'rgba(0,255,136,0.5)' : 'rgba(255,68,102,0.5)'),
      borderColor: months.map(m => m.gap >= 0 ? '#00ff88' : '#ff4466'),
      borderWidth: 1,
      borderRadius: 4,
    }],
  }

  return (
    <div>
      <div className="view-header">
        <h1>🎯 Commercial Capacity Sandbox</h1>
        <p>Instant scenario testing — "Can we take this on?"</p>
      </div>

      {/* Summary Metrics */}
      <div className="metrics-grid">
        <MetricCard id="forecast-demand" label="Total Demand (6mo)" value={`${summary.total_demand_fte} FTE`} sub="Probability-weighted" color="amber" />
        <MetricCard id="forecast-supply" label="Total Supply (6mo)" value={`${summary.total_supply_fte} FTE`} sub="Expiring allocs + bench" color="cyan" />
        <MetricCard id="forecast-gap" label="Overall Gap" value={`${summary.overall_gap > 0 ? '+' : ''}${summary.overall_gap} FTE`} sub={summary.overall_gap >= 0 ? 'Surplus' : 'Shortfall'} color={summary.overall_gap >= 0 ? 'green' : 'red'} />
        <MetricCard id="forecast-critical" label="Critical COEs" value={summary.critical_coes?.length || 0} sub={(summary.critical_coes || []).join(', ') || 'None'} color="purple" />
      </div>

      <div className="split-layout" style={{ marginBottom: 20 }}>
        {/* Capacity Check Form */}
        <div className="glass-card">
          <div className="card-title">🔍 Can We Take This On?</div>
          <div className="form-group">
            <label className="form-label">COE</label>
            <select className="form-select" id="check-coe" value={form.coe} onChange={e => setForm({ ...form, coe: e.target.value })}>
              <option>Data Engineering</option>
              <option>Cloud Systems</option>
              <option>TechOps & Automation</option>
              <option>Analytics & BI</option>
              <option>Strategy & Consulting</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Role Needed</label>
            <select className="form-select" id="check-role" value={form.role} onChange={e => setForm({ ...form, role: e.target.value })}>
              <option>SSE</option><option>SE</option><option>PA</option><option>Enabler</option><option>Sol Con</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">FTE %</label>
            <input className="form-input" id="check-fte" type="number" min={25} max={100} step={25} value={form.fte_pct} onChange={e => setForm({ ...form, fte_pct: parseInt(e.target.value) })} />
          </div>
          <div className="form-group">
            <label className="form-label">Start Date</label>
            <input className="form-input" id="check-date" type="date" value={form.start_date} onChange={e => setForm({ ...form, start_date: e.target.value })} />
          </div>
          <button className="btn btn-primary" id="check-submit" onClick={handleCheck} disabled={checking} style={{ width: '100%', justifyContent: 'center' }}>
            {checking ? '⏳ Checking...' : '🔍 Check Capacity'}
          </button>
        </div>

        {/* Result Panel */}
        <div className="glass-card">
          <div className="card-title">📊 Capacity Check Result</div>
          {!checkResult ? (
            <div className="empty-state">
              <div className="empty-icon">🎯</div>
              <p>Fill in the form and click "Check Capacity" to run a scenario</p>
            </div>
          ) : (
            <div className={`capacity-result ${checkResult.can_fulfill ? 'can-fulfill' : 'cannot-fulfill'}`}>
              <div className="capacity-verdict">
                {checkResult.can_fulfill ? '✅ YES — We Can!' : '❌ Not Right Now'}
              </div>
              <div style={{ fontSize: 14, color: 'var(--text-secondary)', marginBottom: 16 }}>
                Confidence: <strong>{(checkResult.confidence * 100).toFixed(0)}%</strong>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, textAlign: 'left', fontSize: 13 }}>
                <div className="glass-card" style={{ padding: 12 }}>
                  <div style={{ color: 'var(--text-muted)', fontSize: 11 }}>Available Candidates</div>
                  <div style={{ fontFamily: 'var(--font-heading)', fontSize: 24, fontWeight: 700, color: 'var(--accent-cyan)' }}>{checkResult.available_candidates}</div>
                </div>
                <div className="glass-card" style={{ padding: 12 }}>
                  <div style={{ color: 'var(--text-muted)', fontSize: 11 }}>Earliest Start</div>
                  <div style={{ fontFamily: 'var(--font-heading)', fontSize: 16, fontWeight: 600, color: 'var(--accent-green)' }}>{checkResult.earliest_start}</div>
                </div>
              </div>
              {checkResult.candidates?.length > 0 && (
                <div style={{ marginTop: 16, textAlign: 'left' }}>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 8 }}>TOP CANDIDATES</div>
                  {checkResult.candidates.map(c => (
                    <div key={c.employee_id} style={{ display: 'flex', justifyContent: 'space-between', padding: '6px 0', borderBottom: '1px solid var(--border-subtle)', fontSize: 12 }}>
                      <span style={{ color: 'var(--text-primary)' }}>{c.employee_id}</span>
                      <span className={`badge ${c.status === 'Bench' ? 'badge-amber' : 'badge-cyan'}`}>{c.status} · {c.free_fte}% free · {c.seniority}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Demand vs Supply Charts */}
      <div className="split-layout">
        <div className="chart-container">
          <div className="chart-title">📊 6-Month Demand vs Supply</div>
          <Bar data={demandSupplyChart} options={{
            responsive: true,
            plugins: {
              legend: { labels: { color: '#9ca3b8', font: { size: 11 } } },
            },
            scales: {
              y: { beginAtZero: true, grid: { color: 'rgba(255,255,255,0.04)' }, ticks: { color: '#5a6078' } },
              x: { grid: { display: false }, ticks: { color: '#5a6078' } },
            },
          }} />
        </div>

        <div className="chart-container">
          <div className="chart-title">📉 Monthly Gap Analysis</div>
          <Bar data={gapChart} options={{
            responsive: true,
            plugins: { legend: { display: false } },
            scales: {
              y: { grid: { color: 'rgba(255,255,255,0.04)' }, ticks: { color: '#5a6078' } },
              x: { grid: { display: false }, ticks: { color: '#5a6078' } },
            },
          }} />
        </div>
      </div>
    </div>
  )
}
