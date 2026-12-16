import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  ArrowRight,
  Calendar,
  Eye,
  FileText,
  Loader2,
  PlusCircle,
  Trash2,
  X,
} from 'lucide-react'
import ConfirmDialog from '@/components/ConfirmDialog'
import ErrorMessage from '@/components/ErrorMessage'
import { deleteResume, getResumeById, listResumes } from '@/services/resumeService'
import type { ResumeResponse } from '@/types/analysis'

interface ResumesProps {
  onResumeDeleted?: (resumeId: string) => void
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function formatMimeLabel(mime: string, filename: string): string {
  if (mime === 'application/pdf' || filename.toLowerCase().endsWith('.pdf')) {
    return 'PDF'
  }
  if (
    mime === 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' ||
    filename.toLowerCase().endsWith('.docx')
  ) {
    return 'DOCX'
  }
  return mime || 'DOCUMENT'
}

export default function Resumes({ onResumeDeleted }: ResumesProps) {
  const navigate = useNavigate()

  const [resumes, setResumes] = useState<ResumeResponse[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadNonce, setReloadNonce] = useState(0)

  const [inspectedResume, setInspectedResume] = useState<ResumeResponse | null>(null)
  const [inspectLoadingId, setInspectLoadingId] = useState<string | null>(null)

  const [pendingDelete, setPendingDelete] = useState<ResumeResponse | null>(null)
  const [isDeleting, setIsDeleting] = useState(false)

  useEffect(() => {
    let active = true
    setLoading(true)
    setError(null)

    listResumes()
      .then((items) => {
        if (!active) return
        setResumes(items)
        setLoading(false)
      })
      .catch((err) => {
        if (!active) return
        setError(
          err instanceof Error ? err.message : 'Unable to load your resume library.'
        )
        setLoading(false)
      })

    return () => {
      active = false
    }
  }, [reloadNonce])

  const handleInspect = async (id: string) => {
    setInspectLoadingId(id)
    setError(null)
    try {
      const detail = await getResumeById(id)
      setInspectedResume(detail)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load resume details.')
    } finally {
      setInspectLoadingId(null)
    }
  }

  const handleConfirmDelete = async () => {
    if (!pendingDelete || isDeleting) return
    setIsDeleting(true)
    setError(null)

    const target = pendingDelete
    try {
      await deleteResume(target.id)
      onResumeDeleted?.(target.id)
      if (inspectedResume?.id === target.id) {
        setInspectedResume(null)
      }
      setPendingDelete(null)
      setReloadNonce((n) => n + 1)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to delete resume.')
      setPendingDelete(null)
    } finally {
      setIsDeleting(false)
    }
  }

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
            Resume Library
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Reuse uploaded PDF and DOCX resumes in the Analyzer or manage stored files.
          </p>
        </div>

        <Link
          to="/analyzer"
          className="inline-flex items-center justify-center gap-2 self-start sm:self-auto px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 transition-colors shadow-sm"
        >
          <PlusCircle className="w-4 h-4" />
          Upload New Resume
        </Link>
      </div>

      {error && (
        <ErrorMessage
          message={error}
          onRetry={() => setReloadNonce((n) => n + 1)}
          onDismiss={() => setError(null)}
        />
      )}

      {inspectedResume && (
        <div className="bg-white rounded-2xl border border-indigo-200 p-5 shadow-sm space-y-3">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
                Resume Metadata Details
              </p>
              <h2 className="text-base font-bold text-slate-900 mt-0.5 break-all">
                {inspectedResume.originalFileName}
              </h2>
            </div>
            <button
              type="button"
              onClick={() => setInspectedResume(null)}
              aria-label="Close resume details"
              className="p-1 rounded-lg text-slate-400 hover:text-slate-700"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <div className="rounded-lg bg-slate-50 border border-slate-200/80 p-3">
              <dt className="text-slate-500">Resume ID</dt>
              <dd className="font-mono text-slate-800 mt-1 break-all">{inspectedResume.id}</dd>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200/80 p-3">
              <dt className="text-slate-500">Format &amp; MIME Type</dt>
              <dd className="font-semibold text-slate-900 mt-1 break-all">
                {formatMimeLabel(inspectedResume.fileType, inspectedResume.originalFileName)} (
                {inspectedResume.fileType})
              </dd>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200/80 p-3">
              <dt className="text-slate-500">File Size</dt>
              <dd className="font-semibold text-slate-900 mt-1 tabular-nums">
                {formatFileSize(inspectedResume.fileSize)}
              </dd>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200/80 p-3">
              <dt className="text-slate-500">Uploaded At</dt>
              <dd className="font-semibold text-slate-900 mt-1">
                {new Date(inspectedResume.uploadedAt).toLocaleString()}
              </dd>
            </div>
          </dl>
        </div>
      )}

      {loading ? (
        <div
          aria-live="polite"
          className="bg-white rounded-2xl border border-slate-200 p-10 text-center shadow-sm space-y-3"
        >
          <Loader2 className="w-8 h-8 text-indigo-600 animate-spin mx-auto" />
          <p className="text-sm font-semibold text-slate-700">Loading saved resumes...</p>
        </div>
      ) : resumes.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center shadow-sm">
          <div className="w-12 h-12 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center mx-auto mb-4">
            <FileText className="w-6 h-6" />
          </div>
          <h2 className="text-lg font-bold text-slate-900">No Saved Resumes</h2>
          <p className="text-sm text-slate-600 mt-1.5 max-w-md mx-auto">
            Upload your first PDF or DOCX resume from the Analyzer to save it in your library.
          </p>
          <Link
            to="/analyzer"
            className="mt-5 inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 transition-colors"
          >
            Go to Analyzer
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {resumes.map((resume) => {
            const formatLabel = formatMimeLabel(resume.fileType, resume.originalFileName)
            return (
              <div
                key={resume.id}
                className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm flex flex-col justify-between gap-4"
              >
                <div className="flex items-start gap-3.5">
                  <div className="w-11 h-11 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center shrink-0">
                    <FileText className="w-5 h-5" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="px-2 py-0.5 text-[11px] font-bold rounded bg-slate-900 text-white">
                        {formatLabel}
                      </span>
                      <span className="text-xs text-slate-500 tabular-nums">
                        {formatFileSize(resume.fileSize)}
                      </span>
                    </div>
                    <h2 className="text-sm font-semibold text-slate-900 mt-1.5 break-all">
                      {resume.originalFileName}
                    </h2>
                    <p className="inline-flex items-center gap-1 text-xs text-slate-500 mt-1">
                      <Calendar className="w-3.5 h-3.5 text-slate-400" />
                      Uploaded {new Date(resume.uploadedAt).toLocaleString()}
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 pt-3 border-t border-slate-100">
                  <button
                    type="button"
                    onClick={() => navigate('/analyzer', { state: { resumeId: resume.id } })}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 transition-colors"
                  >
                    Use in Analyzer
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    disabled={inspectLoadingId === resume.id}
                    onClick={() => void handleInspect(resume.id)}
                    className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors disabled:opacity-50"
                  >
                    <Eye className="w-3.5 h-3.5" />
                    {inspectLoadingId === resume.id ? 'Loading...' : 'Details'}
                  </button>
                  <button
                    type="button"
                    onClick={() => setPendingDelete(resume)}
                    className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-rose-200 text-xs font-semibold text-rose-700 hover:bg-rose-50 transition-colors ml-auto"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    Delete
                  </button>
                </div>
              </div>
            )
          })}
        </div>
      )}

      <ConfirmDialog
        isOpen={pendingDelete !== null}
        title="Delete Saved Resume?"
        description={
          pendingDelete
            ? `Are you sure you want to permanently delete "${pendingDelete.originalFileName}"?`
            : ''
        }
        warningText="Important: Deleting a resume also permanently deletes all associated analysis reports linked to it due to database cascading."
        confirmLabel="Delete Resume & Associated Analyses"
        isConfirming={isDeleting}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setPendingDelete(null)}
      />
    </div>
  )
}
