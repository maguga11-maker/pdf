import React, { useState, useCallback } from 'react'
import { CombinedRow, updateRow } from '../utils/api'
import { StatusBadge } from './StatusBadge'
import { Check, AlertCircle } from 'lucide-react'

interface Props {
  sessionId: string
  rows: CombinedRow[]
  onRowsChange: (rows: CombinedRow[]) => void
}

const COLUMNS: { key: keyof CombinedRow; label: string; width: string; editable: boolean }[] = [
  { key: 'position',              label: 'Pos.',             width: '60px',  editable: true },
  { key: 'zeichnungsnummer',      label: 'Zeichnungs-Nr.',   width: '160px', editable: true },
  { key: 'artikelbezeichnung',    label: 'Artikelbezeichnung', width: '220px', editable: true },
  { key: 'menge',                 label: 'Menge',            width: '80px',  editable: true },
  { key: 'liefertermin',          label: 'Liefertermin',     width: '120px', editable: true },
  { key: 'zeichnungsnummer_index', label: 'Zng.-Nr._Index',  width: '170px', editable: false },
  { key: 'zeichnung_index',       label: 'Index',            width: '70px',  editable: true },
  { key: 'material',              label: 'Material',         width: '160px', editable: true },
  { key: 'oberflaeche',           label: 'Oberfläche',       width: '160px', editable: true },
  { key: 'status',                label: 'Status',           width: '150px', editable: false },
  { key: 'confidence',            label: 'Confidence',       width: '100px', editable: false },
  { key: 'notes',                 label: 'Hinweise',         width: '220px', editable: false },
]

interface EditState {
  rowId: string
  field: string
  value: string
}

export function ResultsTable({ sessionId, rows, onRowsChange }: Props) {
  const [editing, setEditing] = useState<EditState | null>(null)
  const [saving, setSaving] = useState<string | null>(null)
  const [saveError, setSaveError] = useState<string | null>(null)

  const startEdit = useCallback((rowId: string, field: string, currentValue: string) => {
    setEditing({ rowId, field, value: currentValue || '' })
    setSaveError(null)
  }, [])

  const cancelEdit = useCallback(() => setEditing(null), [])

  const commitEdit = useCallback(async () => {
    if (!editing) return
    const { rowId, field, value } = editing

    const rowIndex = rows.findIndex(r => r.id === rowId)
    if (rowIndex === -1) return

    const updatedRow = { ...rows[rowIndex], [field]: value || undefined }

    // Update zeichnungsnummer_index when relevant fields change
    if (field === 'zeichnungsnummer' || field === 'zeichnung_index') {
      const zng = field === 'zeichnungsnummer' ? value : rows[rowIndex].zeichnungsnummer
      const idx = field === 'zeichnung_index' ? value : rows[rowIndex].zeichnung_index
      updatedRow.zeichnungsnummer_index = zng ? (idx ? `${zng}_${idx}` : zng) : undefined
    }

    const newRows = [...rows]
    newRows[rowIndex] = updatedRow
    onRowsChange(newRows)
    setEditing(null)

    setSaving(rowId)
    try {
      await updateRow(sessionId, rowId, { [field]: value || undefined })
    } catch (e) {
      setSaveError(`Speicherfehler: ${e}`)
    } finally {
      setSaving(null)
    }
  }, [editing, rows, sessionId, onRowsChange])

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') commitEdit()
    if (e.key === 'Escape') cancelEdit()
  }

  const renderCell = (row: CombinedRow, col: typeof COLUMNS[0]) => {
    const rawValue = row[col.key]
    const value = rawValue !== undefined && rawValue !== null ? String(rawValue) : ''

    if (col.key === 'status') return <StatusBadge status={value} />

    if (col.key === 'confidence') {
      const pct = parseFloat(value || '0')
      return (
        <div className="flex items-center gap-1.5">
          <div className="w-16 h-1.5 bg-gray-200 rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full ${pct >= 0.9 ? 'bg-green-500' : pct >= 0.7 ? 'bg-yellow-400' : 'bg-red-400'}`}
              style={{ width: `${pct * 100}%` }}
            />
          </div>
          <span className="text-xs text-gray-500 font-mono">{(pct * 100).toFixed(0)}%</span>
        </div>
      )
    }

    const isEditing = editing?.rowId === row.id && editing?.field === col.key

    if (col.editable) {
      if (isEditing) {
        return (
          <input
            autoFocus
            className="editable-cell border border-brand-300 bg-white rounded px-1 py-0.5 text-sm w-full"
            value={editing!.value}
            onChange={e => setEditing({ ...editing!, value: e.target.value })}
            onBlur={commitEdit}
            onKeyDown={handleKeyDown}
          />
        )
      }
      return (
        <span
          className="block cursor-text hover:bg-blue-50 rounded px-1 py-0.5 min-h-[22px] transition-colors"
          title="Klicken zum Bearbeiten"
          onClick={() => startEdit(row.id, col.key as string, value)}
        >
          {value || <span className="text-gray-300 italic text-xs">—</span>}
        </span>
      )
    }

    return <span className="text-gray-600">{value || <span className="text-gray-300">—</span>}</span>
  }

  return (
    <div>
      {saveError && (
        <div className="mb-3 flex items-center gap-2 text-sm text-red-600 bg-red-50 border border-red-200 rounded-lg px-4 py-2">
          <AlertCircle size={16} />
          {saveError}
        </div>
      )}

      <div className="table-container">
        <table>
          <thead>
            <tr>
              {COLUMNS.map(col => (
                <th key={col.key} style={{ minWidth: col.width }}>
                  {col.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map(row => (
              <tr
                key={row.id}
                className={saving === row.id ? 'opacity-60' : ''}
              >
                {COLUMNS.map(col => (
                  <td key={col.key} style={{ minWidth: col.width }}>
                    {renderCell(row, col)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className="mt-2 text-xs text-gray-400">
        Klicken Sie in eine Zelle, um den Wert zu bearbeiten. Enter zum Bestätigen, Esc zum Abbrechen.
      </p>
    </div>
  )
}
