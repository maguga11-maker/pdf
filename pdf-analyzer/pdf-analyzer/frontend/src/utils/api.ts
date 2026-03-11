import axios from 'axios'

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export const api = axios.create({
  baseURL: API_URL,
  timeout: 120000,
})

export interface CombinedRow {
  id: string
  position?: string
  zeichnungsnummer?: string
  artikelbezeichnung?: string
  menge?: string
  liefertermin?: string
  zeichnung_dateiname?: string
  zeichnung_index?: string
  material?: string
  oberflaeche?: string
  zeichnungsnummer_index?: string
  status: string
  confidence: number
  notes?: string
}

export interface AnalysisResult {
  session_id: string
  anfrage_positionen: any[]
  zeichnungen: any[]
  combined_rows: CombinedRow[]
  warnings: string[]
}

export async function analyzeFiles(
  anfrage: File,
  zeichnungen: File[]
): Promise<AnalysisResult> {
  const formData = new FormData()
  formData.append('anfrage', anfrage)
  zeichnungen.forEach(f => formData.append('zeichnungen', f))

  const res = await api.post<AnalysisResult>('/api/upload/analyze', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return res.data
}

export async function updateRow(
  sessionId: string,
  rowId: string,
  updates: Partial<CombinedRow>
): Promise<void> {
  await api.patch('/api/results/row', {
    session_id: sessionId,
    row_id: rowId,
    updates,
  })
}

export function getExportUrl(sessionId: string, format: 'xlsx' | 'csv'): string {
  return `${API_URL}/api/export/${format}/${sessionId}`
}
