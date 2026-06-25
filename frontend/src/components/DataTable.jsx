import React from 'react'

export default function DataTable({
  columns,
  data,
  onRowClick,
  idField = 'id',
  selectedId = null,
  emptyMessage = 'No data available',
  maxHeight = null,
}) {
  return (
    <div className="data-table-wrapper" style={maxHeight ? { maxHeight, overflowY: 'auto' } : {}}>
      <table className="data-table">
        <thead>
          <tr>
            {columns.map((col, idx) => (
              <th
                key={col.key || idx}
                style={col.style || {}}
                className={col.className || ''}
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {!data || data.length === 0 ? (
            <tr>
              <td colSpan={columns.length} style={{ textAlign: 'center', padding: '24px', color: 'var(--text-muted)' }}>
                {emptyMessage}
              </td>
            </tr>
          ) : (
            data.map((row, rowIdx) => {
              const isSelected = selectedId !== null && row[idField] === selectedId
              return (
                <tr
                  key={row[idField] || rowIdx}
                  className={isSelected ? 'selected' : ''}
                  onClick={() => onRowClick && onRowClick(row)}
                  style={{ cursor: onRowClick ? 'pointer' : 'default' }}
                >
                  {columns.map((col, colIdx) => {
                    const cellValue = row[col.key]
                    return (
                      <td key={col.key || colIdx} style={col.cellStyle || {}} className={col.cellClassName || ''}>
                        {col.render ? col.render(cellValue, row, rowIdx) : cellValue}
                      </td>
                    )
                  })}
                </tr>
              )
            })
          )}
        </tbody>
      </table>
    </div>
  )
}
