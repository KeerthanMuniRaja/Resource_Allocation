import { useState, useEffect } from 'react'
import MetricCard from '../components/MetricCard'
import LoadingSkeleton from '../components/LoadingSkeleton'
import { getOverviewStats, getPipeline, getRecommendations, submitFeedback, getAuditLog } from '../api'

export default function ResourceManager() {
  const [stats, setStats] = useState(null)
  const [pipeline, setPipeline] = useState(null)
  const [selectedReq, setSelectedReq] = useState(null)
  const [recs, setRecs] = useState(null)
  const [auditLog, setAuditLog] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([getOverviewStats(), getPipeline({ status: 'Unresourced' }), getAuditLog()])
      .then(([s, p, a]) => {
        setStats(s)
        setPipeline(p)
        setAuditLog(a || [])
        setLoading(false)
      })
  }, [])

  const handleSelectRequest = async (req) => {
    setSelectedReq(req)
    setRecs(null)
    const data = await getRecommendations(req.request_id)
    setRecs(data)
  }

  const handleFeedback = async (recId, action) => {
    const reason = action === 'reject' ? prompt('Reason for rejection:') : null
    await submitFeedback(recId, action, reason, 'RM Lead')
    const updated = await getAuditLog()
    setAuditLog(updated || [])
  }

  if (loading) return <LoadingSkeleton type="metrics" count={4} />

  const stageBadge = (stage) => {
    if (stage === 'Signed/Pre-staffing') return 'badge-green'
    if (stage === 'Negotiation') return 'badge-amber'
    return 'badge-purple'
  }

  return (
    <div>
      <div className="view-header">
        <h1>⚡ Resource Manager Command Centre</h1>
        <p>AI-powered resource allocation and demand management</p>
      </div>

      {/* Metric Cards */}
      <div className="metrics-grid">
        <MetricCard id="metric-unresourced" label="Unresourced Requests" value={stats?.pipeline?.unresourced || 0} sub="Pipeline demands awaiting staffing" color="red" />
        <MetricCard id="metric-bench" label="Bench Employees" value={stats?.employees?.bench || 0} sub="Available for immediate deployment" color="amber" />
        <MetricCard id="metric-active-projects" label="Active Projects" value={stats?.projects?.active || 0} sub={`${stats?.allocations?.real || 0} real allocations`} color="cyan" />
        <MetricCard id="metric-placeholder" label="Placeholder Records" value={stats?.allocations?.placeholder?.toLocaleString() || 0} sub="Filtered from allocation view" color="purple" />
      </div>

      {/* Main Split: Pipeline Queue + Recommendations */}
      <div className="split-layout" style={{ marginBottom: 20 }}>
        {/* Left: Pipeline Demand Queue */}
        <div className="glass-card">
          <div className="card-title">📋 Unresourced Pipeline Queue</div>
          <div className="data-table-wrapper" style={{ maxHeight: 400, overflowY: 'auto' }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Request</th>
                  <th>Role</th>
                  <th>Stage</th>
                  <th>FTE</th>
                  <th>Prob</th>
                </tr>
              </thead>
              <tbody>
                {(pipeline?.items || []).map(req => (
                  <tr
                    key={req.request_id}
                    id={`pipeline-${req.request_id}`}
                    className={selectedReq?.request_id === req.request_id ? 'selected' : ''}
                    onClick={() => handleSelectRequest(req)}
                  >
                    <td style={{ color: 'var(--text-primary)', fontWeight: 500 }}>{req.request_id}</td>
                    <td>{req.role_needed}</td>
                    <td><span className={`badge ${stageBadge(req.deal_stage)}`}>{req.deal_stage}</span></td>
                    <td>{req.fte_pct}%</td>
                    <td>{(req.probability * 100).toFixed(0)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Right: AI Recommendations Panel */}
        <div className="glass-card">
          <div className="card-title">🤖 AI Recommendations</div>
          {!selectedReq ? (
            <div className="empty-state">
              <div className="empty-icon">🎯</div>
              <p>Select a pipeline demand to see AI-ranked candidates</p>
            </div>
          ) : !recs ? (
            <LoadingSkeleton type="table" count={5} />
          ) : (
            <div>
              <div style={{ marginBottom: 12, padding: '10px 14px', background: 'var(--bg-input)', borderRadius: 'var(--radius-sm)', fontSize: 12 }}>
                <strong style={{ color: 'var(--accent-cyan)' }}>{selectedReq.request_id}</strong>
                <span style={{ color: 'var(--text-muted)', marginLeft: 8 }}>{selectedReq.skills_required?.substring(0, 80)}...</span>
              </div>
              <div style={{ maxHeight: 340, overflowY: 'auto' }}>
                {(recs?.recommendations || []).map((rec, i) => (
                  <div key={rec.employee_id} id={`rec-${rec.employee_id}`} style={{
                    padding: '12px',
                    borderBottom: '1px solid var(--border-subtle)',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 12,
                  }}>
                    <div style={{
                      width: 32, height: 32, borderRadius: '50%',
                      background: i === 0 ? 'linear-gradient(135deg, var(--accent-green), var(--accent-cyan))' : 'var(--bg-input)',
                      display: 'flex', alignItems: 'center', justifyContent: 'center',
                      fontWeight: 700, fontSize: 13, flexShrink: 0,
                    }}>#{rec.rank}</div>
                    <div style={{ flex: 1 }}>
                      <div style={{ fontWeight: 500, fontSize: 13, color: 'var(--text-primary)' }}>
                        {rec.employee_id}
                        <span className={`badge ${rec.status === 'Bench' ? 'badge-amber' : 'badge-cyan'}`} style={{ marginLeft: 8 }}>{rec.status}</span>
                      </div>
                      <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>
                        {rec.coe} · {rec.seniority_band} · {rec.location}
                      </div>
                      <div className="score-bar-container" style={{ marginTop: 6 }}>
                        <div className="score-bar">
                          <div
                            className={`score-bar-fill ${rec.total >= 70 ? 'high' : rec.total >= 45 ? 'medium' : 'low'}`}
                            style={{ width: `${rec.total}%` }}
                          />
                        </div>
                        <span className="score-value" style={{
                          color: rec.total >= 70 ? 'var(--accent-green)' : rec.total >= 45 ? 'var(--accent-amber)' : 'var(--accent-red)',
                        }}>{rec.total}%</span>
                      </div>
                      <div style={{ display: 'flex', gap: 12, marginTop: 4, fontSize: 11, color: 'var(--text-muted)' }}>
                        <span>Skill: {rec.skill_match}%</span>
                        <span>Avail: {rec.availability}%</span>
                        <span>History: {rec.historical}%</span>
                      </div>
                    </div>
                    <div style={{ display: 'flex', gap: 6 }}>
                      <button className="btn btn-success btn-sm" onClick={() => handleFeedback(rec.rank, 'accept')}>✓</button>
                      <button className="btn btn-danger btn-sm" onClick={() => handleFeedback(rec.rank, 'reject')}>✗</button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Bottom: Expiry Calendar + Audit Log */}
      <div className="split-layout">
        {/* Expiry Calendar */}
        <div className="glass-card">
          <div className="card-title">📅 30-Day Allocation Expiry Calendar</div>
          <div className="timeline-strip">
            {Array.from({ length: 10 }, (_, i) => {
              const d = new Date(); d.setDate(d.getDate() + i * 3)
              const daysLeft = i * 3
              return (
                <div key={i} className={`timeline-item ${daysLeft <= 7 ? 'expiring-soon' : daysLeft <= 0 ? 'expired' : ''}`}>
                  <div className="tl-date">{d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short' })}</div>
                  <div className="tl-label">EMP_{String(100 + i * 17).padStart(4, '0')}</div>
                  <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>PRJ_{String(200 + i * 13).padStart(4, '0')}</div>
                </div>
              )
            })}
          </div>
        </div>

        {/* Audit Log */}
        <div className="glass-card">
          <div className="card-title">📝 Feedback Audit Trail</div>
          <ul className="audit-list">
            {(auditLog || []).slice(0, 8).map(log => (
              <li key={log.id} className="audit-item">
                <div className={`audit-icon ${log.action === 'accept' ? 'accept' : 'reject'}`}>
                  {log.action === 'accept' ? '✓' : '✗'}
                </div>
                <div className="audit-content">
                  <div className="audit-action">
                    Rec #{log.recommendation_id} <strong>{log.action}ed</strong> by {log.performed_by}
                    {log.reason && <span style={{ color: 'var(--text-muted)' }}> — {log.reason}</span>}
                  </div>
                  <div className="audit-time">{new Date(log.created_at).toLocaleString()}</div>
                </div>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  )
}
