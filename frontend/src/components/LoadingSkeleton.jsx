export default function LoadingSkeleton({ type = 'card', count = 1 }) {
  const items = Array.from({ length: count })
  if (type === 'metrics') {
    return (
      <div className="metrics-grid">
        {items.map((_, i) => (
          <div key={i} className="skeleton skeleton-card" style={{ height: 100 }} />
        ))}
      </div>
    )
  }
  if (type === 'table') {
    return (
      <div>
        <div className="skeleton skeleton-title" />
        {items.map((_, i) => (
          <div key={i} className="skeleton skeleton-text" style={{ width: `${80 - i * 5}%` }} />
        ))}
      </div>
    )
  }
  if (type === 'chart') {
    return <div className="skeleton skeleton-chart" />
  }
  return (
    <div>
      {items.map((_, i) => (
        <div key={i} className="skeleton skeleton-card" style={{ marginBottom: 12 }} />
      ))}
    </div>
  )
}
