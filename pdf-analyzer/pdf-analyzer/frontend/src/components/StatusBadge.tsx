import React from 'react'

const STATUS_CONFIG: Record<string, { cls: string; short: string }> = {
  'OK':                     { cls: 'status-ok',         short: '✓ OK' },
  'OCR unsicher':           { cls: 'status-ocr',        short: '⚠ OCR' },
  'Feld nicht gefunden':    { cls: 'status-notfound',   short: '✗ Feld fehlt' },
  'keine Zeichnung gefunden': { cls: 'status-nozeichnung', short: '✗ Kein Zng.' },
  'Mehrdeutiger Treffer':   { cls: 'status-ambiguous',  short: '? Mehrdeutig' },
}

interface Props {
  status: string
}

export function StatusBadge({ status }: Props) {
  const cfg = STATUS_CONFIG[status] || { cls: 'bg-gray-100 text-gray-700', short: status }
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${cfg.cls}`}>
      {cfg.short}
    </span>
  )
}
