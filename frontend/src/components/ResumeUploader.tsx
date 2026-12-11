import { useRef, useState } from 'react'
import { CheckCircle2, FileText, Trash2, UploadCloud } from 'lucide-react'
import { MAX_FILE_SIZE_BYTES, MAX_FILE_SIZE_MB } from '@/services/analysisService'

interface ResumeUploaderProps {
  selectedFile: File | null
  onFileSelect: (file: File | null) => void
  validationError: string | null
  onValidationError: (msg: string | null) => void
  disabled?: boolean
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function getExtension(filename: string): string {
  const idx = filename.lastIndexOf('.')
  return idx >= 0 ? filename.slice(idx).toLowerCase() : ''
}

export default function ResumeUploader({
  selectedFile,
  onFileSelect,
  validationError,
  onValidationError,
  disabled = false,
}: ResumeUploaderProps) {
  const inputRef = useRef<HTMLInputElement | null>(null)
  const [isDragging, setIsDragging] = useState(false)

  const validateAndSetFile = (file: File | undefined) => {
    if (!file) return

    const ext = getExtension(file.name)
    if (ext !== '.pdf' && ext !== '.docx') {
      onFileSelect(null)
      onValidationError('Unsupported file format. Please upload a .pdf or .docx resume.')
      return
    }

    if (file.size === 0) {
      onFileSelect(null)
      onValidationError('The selected file is empty (0 bytes). Please choose a valid resume.')
      return
    }

    if (file.size > MAX_FILE_SIZE_BYTES) {
      onFileSelect(null)
      onValidationError(
        `File size (${formatFileSize(file.size)}) exceeds the ${MAX_FILE_SIZE_MB} MB limit.`
      )
      return
    }

    onValidationError(null)
    onFileSelect(file)
  }

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(false)
    if (disabled) return
    validateAndSetFile(e.dataTransfer.files?.[0])
  }

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    validateAndSetFile(e.target.files?.[0])
    // Reset input so re-selecting the same filename triggers onChange
    e.target.value = ''
  }

  const fileExt = selectedFile ? getExtension(selectedFile.name).replace('.', '').toUpperCase() : ''

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm flex flex-col h-full">
      <div className="flex items-center justify-between gap-2 mb-4">
        <div>
          <h2 className="text-base font-semibold text-slate-900">1. Upload Resume</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Accepted formats: PDF or DOCX (max {MAX_FILE_SIZE_MB} MB)
          </p>
        </div>
        {selectedFile && (
          <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-1 rounded-full">
            <CheckCircle2 className="w-3.5 h-3.5" />
            Ready
          </span>
        )}
      </div>

      <input
        ref={inputRef}
        id="resume-file-input"
        type="file"
        accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        onChange={handleChange}
        disabled={disabled}
        className="sr-only"
      />

      {!selectedFile ? (
        <div
          onDragOver={(e) => {
            e.preventDefault()
            if (!disabled) setIsDragging(true)
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          className={`flex-1 min-h-[220px] rounded-xl border-2 border-dashed p-6 flex flex-col items-center justify-center text-center transition-colors ${
            isDragging
              ? 'border-indigo-500 bg-indigo-50/70'
              : 'border-slate-300 bg-slate-50/60 hover:border-slate-400'
          } ${disabled ? 'opacity-60 cursor-not-allowed' : 'cursor-pointer'}`}
          onClick={() => {
            if (!disabled) inputRef.current?.click()
          }}
          role="button"
          tabIndex={0}
          aria-label="Upload resume PDF or DOCX"
          onKeyDown={(e) => {
            if ((e.key === 'Enter' || e.key === ' ') && !disabled) {
              e.preventDefault()
              inputRef.current?.click()
            }
          }}
        >
          <div className="w-12 h-12 rounded-xl bg-white border border-slate-200 shadow-sm flex items-center justify-center text-indigo-600 mb-3">
            <UploadCloud className="w-6 h-6" />
          </div>
          <p className="text-sm font-semibold text-slate-800">
            Drag and drop your resume here
          </p>
          <p className="text-xs text-slate-500 mt-1 mb-4">
            PDF or DOCX with selectable text • Up to {MAX_FILE_SIZE_MB} MB
          </p>
          <button
            type="button"
            disabled={disabled}
            onClick={(e) => {
              e.stopPropagation()
              inputRef.current?.click()
            }}
            className="px-4 py-2 rounded-lg bg-white border border-slate-300 text-slate-700 text-xs font-semibold hover:bg-slate-100 transition-colors shadow-sm"
          >
            Browse Files
          </button>
        </div>
      ) : (
        <div className="flex-1 min-h-[220px] rounded-xl border border-emerald-200 bg-emerald-50/40 p-5 flex flex-col justify-between">
          <div className="flex items-start gap-3.5">
            <div className="w-11 h-11 rounded-lg bg-white border border-emerald-200 text-emerald-700 flex items-center justify-center shrink-0 shadow-sm">
              <FileText className="w-5 h-5" />
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 text-[11px] font-bold rounded bg-slate-900 text-white">
                  {fileExt || 'FILE'}
                </span>
                <span className="text-xs text-slate-500 tabular-nums">
                  {formatFileSize(selectedFile.size)}
                </span>
              </div>
              <p className="text-sm font-semibold text-slate-900 mt-1.5 break-all">
                {selectedFile.name}
              </p>
              <p className="text-xs text-emerald-700 mt-1">
                File validated locally and ready for AI analysis.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 pt-4 border-t border-emerald-200/70 mt-4">
            <button
              type="button"
              disabled={disabled}
              onClick={() => inputRef.current?.click()}
              className="px-3.5 py-2 rounded-lg bg-white border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors disabled:opacity-50"
            >
              Change File
            </button>
            <button
              type="button"
              disabled={disabled}
              onClick={() => {
                onFileSelect(null)
                onValidationError(null)
              }}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold text-rose-700 hover:bg-rose-50 transition-colors disabled:opacity-50"
            >
              <Trash2 className="w-3.5 h-3.5" />
              Remove
            </button>
          </div>
        </div>
      )}

      {validationError && (
        <p role="alert" className="text-xs font-medium text-rose-600 mt-3">
          {validationError}
        </p>
      )}
    </div>
  )
}
