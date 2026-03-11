import React, { useCallback, useState } from 'react'
import { Upload, FileText, X } from 'lucide-react'

interface SingleUploadProps {
  label: string
  accept?: string
  file: File | null
  onChange: (f: File | null) => void
}

export function SingleFileUpload({ label, accept = '.pdf', file, onChange }: SingleUploadProps) {
  const [dragging, setDragging] = useState(false)

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setDragging(false)
    const dropped = e.dataTransfer.files[0]
    if (dropped) onChange(dropped)
  }, [onChange])

  return (
    <div
      onDragOver={e => { e.preventDefault(); setDragging(true) }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
      className={`relative border-2 border-dashed rounded-xl p-5 transition-colors cursor-pointer
        ${dragging ? 'border-brand-500 bg-brand-50' : 'border-border hover:border-brand-300 hover:bg-blue-50/30'}`}
      onClick={() => !file && document.getElementById(`single-${label}`)?.click()}
    >
      <input
        id={`single-${label}`}
        type="file"
        accept={accept}
        className="hidden"
        onChange={e => onChange(e.target.files?.[0] || null)}
      />
      {file ? (
        <div className="flex items-center gap-3">
          <FileText className="text-brand-600 shrink-0" size={22} />
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium text-gray-800 truncate">{file.name}</p>
            <p className="text-xs text-gray-400">{(file.size / 1024).toFixed(0)} KB</p>
          </div>
          <button
            onClick={e => { e.stopPropagation(); onChange(null) }}
            className="text-gray-400 hover:text-red-500 transition-colors"
          >
            <X size={16} />
          </button>
        </div>
      ) : (
        <div className="flex flex-col items-center gap-2 text-gray-400">
          <Upload size={28} />
          <span className="text-sm font-medium">{label}</span>
          <span className="text-xs">Klicken oder Datei hierher ziehen</span>
        </div>
      )}
    </div>
  )
}

interface MultiUploadProps {
  label: string
  accept?: string
  files: File[]
  onChange: (files: File[]) => void
}

export function MultiFileUpload({ label, accept = '.pdf', files, onChange }: MultiUploadProps) {
  const [dragging, setDragging] = useState(false)

  const addFiles = useCallback((newFiles: FileList | null) => {
    if (!newFiles) return
    const arr = Array.from(newFiles)
    const existing = new Set(files.map(f => f.name))
    const unique = arr.filter(f => !existing.has(f.name))
    onChange([...files, ...unique])
  }, [files, onChange])

  const removeFile = (name: string) => onChange(files.filter(f => f.name !== name))

  return (
    <div className="space-y-2">
      <div
        onDragOver={e => { e.preventDefault(); setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={e => { e.preventDefault(); setDragging(false); addFiles(e.dataTransfer.files) }}
        onClick={() => document.getElementById('multi-upload')?.click()}
        className={`border-2 border-dashed rounded-xl p-5 cursor-pointer transition-colors
          ${dragging ? 'border-brand-500 bg-brand-50' : 'border-border hover:border-brand-300 hover:bg-blue-50/30'}`}
      >
        <input
          id="multi-upload"
          type="file"
          accept={accept}
          multiple
          className="hidden"
          onChange={e => addFiles(e.target.files)}
        />
        <div className="flex flex-col items-center gap-2 text-gray-400">
          <Upload size={28} />
          <span className="text-sm font-medium">{label}</span>
          <span className="text-xs">Mehrere Dateien möglich</span>
        </div>
      </div>

      {files.length > 0 && (
        <div className="space-y-1 max-h-48 overflow-y-auto">
          {files.map(f => (
            <div key={f.name} className="flex items-center gap-2 px-3 py-2 bg-white border border-border rounded-lg">
              <FileText size={14} className="text-brand-500 shrink-0" />
              <span className="flex-1 text-sm truncate text-gray-700">{f.name}</span>
              <span className="text-xs text-gray-400 shrink-0">{(f.size / 1024).toFixed(0)} KB</span>
              <button onClick={() => removeFile(f.name)} className="text-gray-300 hover:text-red-500">
                <X size={14} />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
