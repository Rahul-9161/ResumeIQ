import { useRef, useState } from 'react'
import { CheckCircle2, FileText, Trash2, UploadCloud } from 'lucide-react'
import { MAX_FILE_SIZE_BYTES, MAX_FILE_SIZE_MB } from '@/services/resumeService'
import type { ResumeResponse } from '@/types/analysis'

export type ResumeInputMode = 'upload' | 'saved'

interface ResumeUploaderProps {
  selectedFile: File | null
  onFileSelect: (file: File | null) => void
  validationError: string | null
  onValidationError: (msg: string | null) => void
  disabled?: boolean
  mode?: ResumeInputMode
  onModeChange?: (mode: ResumeInputMode) => void
  savedResumes?: ResumeResponse[]
  selectedSavedResumeId?: string | null
  onSelectSavedResume?: (id: string) => void
  persistedResumeId?: string | null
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
  mode = 'upload',
  onModeChange,
  savedResumes = [],
  selectedSavedResumeId = null,
  onSelectSavedResume,
  persistedResumeId = null,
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
    e.target.value = ''
  }

  const selectedSavedResume =
    savedResumes.find((item) => item.id === selectedSavedResumeId) ?? null
  const isReady =
    mode === 'saved' ? selectedSavedResume !== null : selectedFile !== null
  const fileExt = selectedFile
    ? getExtension(selectedFile.name).replace('.', '').toUpperCase()
    : ''

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm flex flex-col h-full">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div>
          <h2 className="text-base font-semibold text-slate-900">1. Select Resume</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Upload PDF/DOCX (max {MAX_FILE_SIZE_MB} MB) or reuse a saved resume
          </p>
        </div>
        {isReady && (
          <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-1 rounded-full">
            <CheckCircle2 className="w-3.5 h-3.5" />
            Ready
          </span>
        )}
      </div>

      {savedResumes.length > 0 && onModeChange && (
        <div className="inline-flex rounded-lg bg-slate-100 p-1 mb-4 self-start" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'upload'}
            disabled={disabled}
            onClick={() => onModeChange('upload')}
            className={`px-3 py-1.5 rounded-md text-xs font-semibold transition-colors ${
              mode === 'upload'
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Upload New
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'saved'}
            disabled={disabled}
            onClick={() => onModeChange('saved')}
            className={`px-3 py-1.5 rounded-md text-xs font-semibold transition-colors ${
              mode === 'saved'
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Use Saved ({savedResumes.length})
          </button>
        </div>
      )}

      {mode === 'saved' && savedResumes.length > 0 ? (
        <div className="flex-1 flex flex-col justify-between rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-4">
          <div>
            <label
              htmlFor="saved-resume-select"
              className="block text-xs font-semibold text-slate-700 mb-2"
            >
              Choose a Saved Resume
            </label>
            <select
              id="saved-resume-select"
              value={selectedSavedResumeId ?? ''}
              disabled={disabled}
              onChange={(e) => onSelectSavedResume?.(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 disabled:bg-slate-100"
            >
              <option value="">-- Select a resume --</option>
              {savedResumes.map((resume) => (
                <option key={resume.id} value={resume.id}>
                  {resume.originalFileName} ({formatFileSize(resume.fileSize)})
                </option>
              ))}
            </select>
          </div>

          {selectedSavedResume ? (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-4 flex items-start gap-3">
              <div className="w-10 h-10 rounded-lg bg-white border border-emerald-200 text-emerald-700 flex items-center justify-center shrink-0">
                <FileText className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <p className="text-sm font-semibold text-slate-900 break-all">
                  {selectedSavedResume.originalFileName}
                </p>
                <p className="text-xs text-slate-600 mt-0.5">
                  {formatFileSize(selectedSavedResume.fileSize)} • Uploaded{' '}
                  {new Date(selectedSavedResume.uploadedAt).toLocaleDateString()}
                </p>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-500">
              Select a previously uploaded PDF or DOCX resume to analyze without re-uploading.
            </p>
          )}
        </div>
      ) : (
        <>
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
                    {persistedResumeId
                      ? 'Uploaded to your workspace and ready for retry without re-uploading.'
                      : 'File validated locally and ready for upload & AI analysis.'}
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
        </>
      )}

      {validationError && (
        <p role="alert" className="text-xs font-medium text-rose-600 mt-3">
          {validationError}
        </p>
      )}
    </div>
  )
}
