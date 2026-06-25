export default function RAGBadge({ status }) {
  const s = (status || 'green').toLowerCase()
  return (
    <span className={`badge badge-${s === 'red' ? 'red' : s === 'amber' ? 'amber' : 'green'}`}>
      <span className={`rag-dot ${s}`} />
      {status || 'Green'}
    </span>
  )
}
