import React, { useState } from 'react'
import Head from 'next/head'
import { FileText, Upload, Download, AlertTriangle, CheckCircle, Loader2, FileSpreadsheet } from 'lucide-react'
import { analyzeFiles, getExportUrl, CombinedRow, AnalysisResult } from '../utils/api'
import { SingleFileUpload, MultiFileUpload } from '../components/FileUpload'
import { ResultsTable } from '../components/ResultsTable'

type Phase = 'upload' | 'loading' | 'result' | 'error'

export default function HomePage() {
  const [phase, setPhase] = useState<Phase>('upload')
  const [anfrageFile, setAnfrageFile] = useState<File | null>(null)
  const [zeichnungFiles, setZeichnungFiles] = useState<File[]>([])
  const [result, setResult] = useState<AnalysisResult | null>(null)
  const [rows, setRows] = useState<CombinedRow[]>([])
  const [error, setError] = useState<string>('')
  const [progress, setProgress] = useState<string>('')

  const canAnalyze = anfrageFile && zeichnungFiles.length > 0

  const handleAnalyze = async () => {
    if (!canAnalyze) return
    setPhase('loading')
    setError('')

    try {
      setProgress('PDFs werden hochgeladen...')
      const res = await analyzeFiles(anfrageFile!, zeichnungFiles)
      setResult(res)
      setRows(res.combined_rows)
      setPhase('result')
    } catch (e: any) {
      const msg = e?.response?.data?.detail || e?.message || 'Unbekannter Fehler'
      setError(msg)
      setPhase('error')
    }
  }

  const handleReset = () => {
    setPhase('upload')
    setAnfrageFile(null)
    setZeichnungFiles([])
    setResult(null)
    setRows([])
    setError('')
  }

  const statusCounts = rows.reduce<Record<string, number>>((acc, r) => {
    acc[r.status] = (acc[r.status] || 0) + 1
    return acc
  }, {})

  return (
    <>
      <Head>
        <title>PDF Analyzer – Anfrage & Zeichnungsauswertung</title>
        <meta name="description" content="Technische PDF-Auswertung für Anfragen und Zeichnungen" />
      </Head>

      <div className="min-h-screen bg-surface">
        {/* Header */}
        <header className="bg-brand-800 text-white">
          <div className="max-w-7xl mx-auto px-6 py-4 flex items-center gap-4">
            <div className="bg-white/10 rounded-lg p-2">
              <FileText size={24} />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight">PDF Analyzer</h1>
              <p className="text-blue-200 text-xs">Anfrage- & Zeichnungsauswertung · Deutsche Technische Dokumente</p>
            </div>
          </div>
        </header>

        <main className="max-w-7xl mx-auto px-6 py-8 space-y-6">

          {/* Upload Phase */}
          {phase === 'upload' && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="card p-6 space-y-4">
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-full bg-brand-100 text-brand-700 flex items-center justify-center font-bold text-sm">1</div>
                  <div>
                    <h2 className="font-semibold text-gray-800">Anfrage-PDF</h2>
                    <p className="text-xs text-gray-500">Enthält Positionen, Zeichnungsnummern, Mengen und Liefertermine</p>
                  </div>
                </div>
                <SingleFileUpload
                  label="Anfrage-PDF hochladen"
                  file={anfrageFile}
                  onChange={setAnfrageFile}
                />
              </div>

              <div className="card p-6 space-y-4">
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-full bg-brand-100 text-brand-700 flex items-center justify-center font-bold text-sm">2</div>
                  <div>
                    <h2 className="font-semibold text-gray-800">Zeichnungs-PDFs</h2>
                    <p className="text-xs text-gray-500">Technische Zeichnungen mit Werkstoff, Oberfläche und Index</p>
                  </div>
                </div>
                <MultiFileUpload
                  label="Zeichnungs-PDFs hochladen"
                  files={zeichnungFiles}
                  onChange={setZeichnungFiles}
                />
              </div>

              <div className="lg:col-span-2 flex justify-center">
                <button
                  className="btn-primary text-base px-8 py-3"
                  onClick={handleAnalyze}
                  disabled={!canAnalyze}
                >
                  <Upload size={20} />
                  Analyse starten
                  {canAnalyze && (
                    <span className="ml-2 bg-white/20 px-2 py-0.5 rounded text-xs">
                      {zeichnungFiles.length} Zeichnung{zeichnungFiles.length !== 1 ? 'en' : ''}
                    </span>
                  )}
                </button>
              </div>

              <div className="lg:col-span-2 card p-4">
                <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-3">Unterstützte Zeichnungsnummer-Formate</h3>
                <div className="flex flex-wrap gap-2">
                  {['58-1517-3001', '58-1885-3A05', '58-1517-3001_03', '12-4567-8901', '100-12345-AB01_B'].map(num => (
                    <code key={num} className="bg-gray-100 text-gray-700 px-3 py-1 rounded-full text-xs font-mono">
                      {num}
                    </code>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Loading Phase */}
          {phase === 'loading' && (
            <div className="flex flex-col items-center justify-center py-32 gap-6">
              <div className="relative">
                <div className="w-16 h-16 border-4 border-brand-200 rounded-full" />
                <div className="w-16 h-16 border-4 border-brand-600 border-t-transparent rounded-full animate-spin absolute inset-0" />
              </div>
              <div className="text-center">
                <p className="font-semibold text-gray-700 text-lg">{progress || 'Analysiere...'}</p>
                <p className="text-sm text-gray-400 mt-1">PDFs werden extrahiert und gematcht</p>
              </div>
            </div>
          )}

          {/* Error Phase */}
          {phase === 'error' && (
            <div className="card p-8 flex flex-col items-center gap-4 text-center">
              <div className="w-12 h-12 bg-red-100 rounded-full flex items-center justify-center">
                <AlertTriangle className="text-red-500" size={24} />
              </div>
              <div>
                <h2 className="font-semibold text-gray-800 text-lg">Fehler bei der Analyse</h2>
                <p className="text-gray-500 mt-1 text-sm max-w-md">{error}</p>
              </div>
              <button className="btn-secondary" onClick={handleReset}>Neu beginnen</button>
            </div>
          )}

          {/* Result Phase */}
          {phase === 'result' && result && (
            <div className="space-y-4">
              {/* Summary bar */}
              <div className="card p-4 flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-6">
                  <div className="flex items-center gap-2">
                    <CheckCircle className="text-green-500" size={18} />
                    <span className="text-sm font-medium text-gray-700">
                      {rows.length} Zeilen
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {Object.entries(statusCounts).map(([status, count]) => (
                      <span key={status} className="text-xs bg-gray-100 text-gray-600 px-2 py-1 rounded-full">
                        {status}: <strong>{count}</strong>
                      </span>
                    ))}
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  <button className="btn-secondary text-sm" onClick={handleReset}>
                    <Upload size={16} />
                    Neue Analyse
                  </button>
                  <a
                    href={getExportUrl(result.session_id, 'xlsx')}
                    className="btn-primary text-sm"
                    download
                  >
                    <FileSpreadsheet size={16} />
                    XLSX
                  </a>
                  <a
                    href={getExportUrl(result.session_id, 'csv')}
                    className="btn-secondary text-sm"
                    download
                  >
                    <Download size={16} />
                    CSV
                  </a>
                </div>
              </div>

              {/* Warnings */}
              {result.warnings.length > 0 && (
                <div className="card p-4 border-l-4 border-yellow-400 bg-yellow-50">
                  <div className="flex items-start gap-2">
                    <AlertTriangle className="text-yellow-500 shrink-0 mt-0.5" size={16} />
                    <div>
                      <p className="text-sm font-medium text-yellow-800">Hinweise</p>
                      <ul className="mt-1 space-y-0.5">
                        {result.warnings.map((w, i) => (
                          <li key={i} className="text-xs text-yellow-700">{w}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </div>
              )}

              {/* Table */}
              <div className="card p-4">
                <ResultsTable
                  sessionId={result.session_id}
                  rows={rows}
                  onRowsChange={setRows}
                />
              </div>
            </div>
          )}
        </main>
      </div>
    </>
  )
}
