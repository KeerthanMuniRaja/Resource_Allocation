export default function MetricCard({ label, value, sub, color = 'cyan', id }) {
  return (
    <div className={`metric-card ${color}`} id={id}>
      <div className="metric-label">{label}</div>
      <div className="metric-value">{value}</div>
      {sub && <div className="metric-sub">{sub}</div>}
    </div>
  )
}
