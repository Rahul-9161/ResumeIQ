import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  ArrowRight,
  Briefcase,
  Calendar,
  Eye,
  Loader2,
  Pencil,
  PlusCircle,
  Trash2,
  X,
} from 'lucide-react'
import ConfirmDialog from '@/components/ConfirmDialog'
import ErrorMessage from '@/components/ErrorMessage'
import { ApiClientError } from '@/services/api'
import {
  deleteJobDescription,
  getJobDescriptionById,
  listJobDescriptions,
  MAX_JOB_DESCRIPTION_CHARS,
  MAX_JOB_TITLE_CHARS,
  MIN_JOB_DESCRIPTION_CHARS,
  MIN_JOB_TITLE_CHARS,
  updateJobDescription,
} from '@/services/jobService'
import type { JobDescriptionResponse } from '@/types/analysis'

interface JobsProps {
  onJobDeleted?: (jobId: string) => void
}

export default function Jobs({ onJobDeleted }: JobsProps) {
  const navigate = useNavigate()

  const [jobs, setJobs] = useState<JobDescriptionResponse[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadNonce, setReloadNonce] = useState(0)

  const [inspectedJob, setInspectedJob] = useState<JobDescriptionResponse | null>(null)
  const [inspectLoadingId, setInspectLoadingId] = useState<string | null>(null)

  const [editingJob, setEditingJob] = useState<JobDescriptionResponse | null>(null)
  const [editTitle, setEditTitle] = useState('')
  const [editDescription, setEditDescription] = useState('')
  const [editErrors, setEditErrors] = useState<{
    jobTitle?: string
    description?: string
    form?: string
  }>({})
  const [isSavingEdit, setIsSavingEdit] = useState(false)

  const [pendingDelete, setPendingDelete] = useState<JobDescriptionResponse | null>(null)
  const [isDeleting, setIsDeleting] = useState(false)

  useEffect(() => {
    let active = true
    setLoading(true)
    setError(null)

    listJobDescriptions()
      .then((items) => {
        if (!active) return
        setJobs(items)
        setLoading(false)
      })
      .catch((err) => {
        if (!active) return
        setError(
          err instanceof Error ? err.message : 'Unable to load saved job descriptions.'
        )
        setLoading(false)
      })

    return () => {
      active = false
    }
  }, [reloadNonce])

  useEffect(() => {
    if (!editingJob) return
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !isSavingEdit) {
        setEditingJob(null)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [editingJob, isSavingEdit])

  const handleInspect = async (id: string) => {
    setInspectLoadingId(id)
    setError(null)
    try {
      const detail = await getJobDescriptionById(id)
      setInspectedJob(detail)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load job description details.')
    } finally {
      setInspectLoadingId(null)
    }
  }

  const openEdit = (job: JobDescriptionResponse) => {
    setEditingJob(job)
    setEditTitle(job.jobTitle)
    setEditDescription(job.description)
    setEditErrors({})
  }

  const validateEdit = (): boolean => {
    const errs: { jobTitle?: string; description?: string } = {}
    const trimmedTitle = editTitle.trim()
    const trimmedDesc = editDescription.trim()

    if (!trimmedTitle) {
      errs.jobTitle = 'Job title is required.'
    } else if (trimmedTitle.length < MIN_JOB_TITLE_CHARS) {
      errs.jobTitle = `Job title must be at least ${MIN_JOB_TITLE_CHARS} characters.`
    } else if (editTitle.length > MAX_JOB_TITLE_CHARS) {
      errs.jobTitle = `Job title must not exceed ${MAX_JOB_TITLE_CHARS} characters.`
    }

    if (!trimmedDesc) {
      errs.description = 'Job description is required.'
    } else if (trimmedDesc.length < MIN_JOB_DESCRIPTION_CHARS) {
      errs.description = `Job description must contain at least ${MIN_JOB_DESCRIPTION_CHARS} non-whitespace characters.`
    }

    setEditErrors(errs)
    return Object.keys(errs).length === 0
  }

  const handleSaveEdit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    if (!editingJob || isSavingEdit) return
    if (!validateEdit()) return

    setIsSavingEdit(true)
    setEditErrors({})
    try {
      const updated = await updateJobDescription(editingJob.id, {
        jobTitle: editTitle,
        description: editDescription,
      })
      setJobs((prev) => prev.map((item) => (item.id === updated.id ? updated : item)))
      if (inspectedJob?.id === updated.id) {
        setInspectedJob(updated)
      }
      setEditingJob(null)
    } catch (err) {
      if (err instanceof ApiClientError && err.validationErrors) {
        setEditErrors({
          jobTitle: err.validationErrors.jobTitle,
          description: err.validationErrors.description,
          form: err.message,
        })
      } else {
        setEditErrors({
          form: err instanceof Error ? err.message : 'Unable to update job description.',
        })
      }
    } finally {
      setIsSavingEdit(false)
    }
  }

  const handleConfirmDelete = async () => {
    if (!pendingDelete || isDeleting) return
    setIsDeleting(true)
    setError(null)

    const target = pendingDelete
    try {
      await deleteJobDescription(target.id)
      onJobDeleted?.(target.id)
      if (inspectedJob?.id === target.id) {
        setInspectedJob(null)
      }
      if (editingJob?.id === target.id) {
        setEditingJob(null)
      }
      setPendingDelete(null)
      setReloadNonce((n) => n + 1)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to delete job description.')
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
            Job Descriptions
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Inspect, edit, reuse, or remove saved target role descriptions.
          </p>
        </div>

        <Link
          to="/analyzer"
          className="inline-flex items-center justify-center gap-2 self-start sm:self-auto px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 transition-colors shadow-sm"
        >
          <PlusCircle className="w-4 h-4" />
          New Job in Analyzer
        </Link>
      </div>

      {error && (
        <ErrorMessage
          message={error}
          onRetry={() => setReloadNonce((n) => n + 1)}
          onDismiss={() => setError(null)}
        />
      )}

      {inspectedJob && (
        <div className="bg-white rounded-2xl border border-indigo-200 p-6 shadow-sm space-y-3">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
                Saved Job Description Details
              </p>
              <h2 className="text-lg font-bold text-slate-900 mt-0.5">{inspectedJob.jobTitle}</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Created {new Date(inspectedJob.createdAt).toLocaleString()} • Updated{' '}
                {new Date(inspectedJob.updatedAt).toLocaleString()}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setInspectedJob(null)}
              aria-label="Close job details"
              className="p-1 rounded-lg text-slate-400 hover:text-slate-700"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-sm text-slate-700 whitespace-pre-line leading-relaxed max-h-72 overflow-y-auto">
            {inspectedJob.description}
          </div>
        </div>
      )}

      {editingJob && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-[1px]"
          role="dialog"
          aria-modal="true"
          aria-labelledby="edit-job-title"
        >
          <div className="w-full max-w-2xl rounded-2xl bg-white border border-slate-200 shadow-xl p-6 space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 id="edit-job-title" className="text-lg font-bold text-slate-900">
                  Edit Job Description
                </h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Update the target role title and description requirements.
                </p>
              </div>
              <button
                type="button"
                disabled={isSavingEdit}
                onClick={() => setEditingJob(null)}
                aria-label="Close edit dialog"
                className="p-1 rounded-lg text-slate-400 hover:text-slate-700"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {editErrors.form && <ErrorMessage message={editErrors.form} />}

            <form onSubmit={(e) => void handleSaveEdit(e)} noValidate className="space-y-4">
              <div>
                <label
                  htmlFor="edit-job-title-input"
                  className="block text-xs font-semibold text-slate-700 mb-1"
                >
                  Target Job Title <span className="text-rose-600">*</span>
                </label>
                <input
                  id="edit-job-title-input"
                  type="text"
                  value={editTitle}
                  maxLength={MAX_JOB_TITLE_CHARS}
                  disabled={isSavingEdit}
                  onChange={(e) => {
                    setEditTitle(e.target.value)
                    setEditErrors((prev) => ({ ...prev, jobTitle: undefined, form: undefined }))
                  }}
                  className={`w-full rounded-lg border px-3.5 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 ${
                    editErrors.jobTitle
                      ? 'border-rose-400 focus:ring-rose-500/20 focus:border-rose-500'
                      : 'border-slate-300 focus:ring-indigo-500/20 focus:border-indigo-500'
                  }`}
                />
                {editErrors.jobTitle && (
                  <p className="text-xs text-rose-600 mt-1">{editErrors.jobTitle}</p>
                )}
              </div>

              <div>
                <label
                  htmlFor="edit-job-desc-input"
                  className="block text-xs font-semibold text-slate-700 mb-1"
                >
                  Job Description <span className="text-rose-600">*</span>
                </label>
                <textarea
                  id="edit-job-desc-input"
                  rows={8}
                  value={editDescription}
                  maxLength={MAX_JOB_DESCRIPTION_CHARS}
                  disabled={isSavingEdit}
                  onChange={(e) => {
                    setEditDescription(e.target.value)
                    setEditErrors((prev) => ({ ...prev, description: undefined, form: undefined }))
                  }}
                  className={`w-full rounded-xl border p-3.5 text-sm text-slate-900 focus:outline-none focus:ring-2 ${
                    editErrors.description
                      ? 'border-rose-400 focus:ring-rose-500/20 focus:border-rose-500'
                      : 'border-slate-300 focus:ring-indigo-500/20 focus:border-indigo-500'
                  }`}
                />
                <div className="flex items-center justify-between gap-2 mt-1 text-xs">
                  <span className={editErrors.description ? 'text-rose-600' : 'text-slate-500'}>
                    {editErrors.description ||
                      `Minimum ${MIN_JOB_DESCRIPTION_CHARS} non-whitespace characters required.`}
                  </span>
                  <span className="tabular-nums text-slate-500">
                    {editDescription.trim().length} chars
                  </span>
                </div>
              </div>

              <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-2.5 pt-2">
                <button
                  type="button"
                  disabled={isSavingEdit}
                  onClick={() => setEditingJob(null)}
                  className="px-4 py-2 rounded-xl border border-slate-300 bg-white text-sm font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSavingEdit}
                  className="inline-flex items-center justify-center gap-2 px-5 py-2 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 disabled:opacity-60"
                >
                  {isSavingEdit && <Loader2 className="w-4 h-4 animate-spin" />}
                  {isSavingEdit ? 'Saving...' : 'Save Changes'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {loading ? (
        <div
          aria-live="polite"
          className="bg-white rounded-2xl border border-slate-200 p-10 text-center shadow-sm space-y-3"
        >
          <Loader2 className="w-8 h-8 text-indigo-600 animate-spin mx-auto" />
          <p className="text-sm font-semibold text-slate-700">Loading saved job descriptions...</p>
        </div>
      ) : jobs.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center shadow-sm">
          <div className="w-12 h-12 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center mx-auto mb-4">
            <Briefcase className="w-6 h-6" />
          </div>
          <h2 className="text-lg font-bold text-slate-900">No Saved Job Descriptions</h2>
          <p className="text-sm text-slate-600 mt-1.5 max-w-md mx-auto">
            Create your first job description in the Analyzer to save and reuse role specifications.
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
          {jobs.map((job) => (
            <div
              key={job.id}
              className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm flex flex-col justify-between gap-4"
            >
              <div>
                <div className="flex items-start gap-3">
                  <div className="w-10 h-10 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center shrink-0">
                    <Briefcase className="w-5 h-5" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <h2 className="text-sm font-semibold text-slate-900 break-words">
                      {job.jobTitle}
                    </h2>
                    <p className="inline-flex items-center gap-1 text-xs text-slate-500 mt-0.5">
                      <Calendar className="w-3.5 h-3.5 text-slate-400" />
                      Updated {new Date(job.updatedAt).toLocaleString()}
                    </p>
                  </div>
                </div>
                <p className="text-xs text-slate-600 mt-3 line-clamp-3 whitespace-pre-line">
                  {job.description}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => navigate('/analyzer', { state: { jobId: job.id } })}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 transition-colors"
                >
                  Use in Analyzer
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
                <button
                  type="button"
                  disabled={inspectLoadingId === job.id}
                  onClick={() => void handleInspect(job.id)}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors"
                >
                  <Eye className="w-3.5 h-3.5" />
                  {inspectLoadingId === job.id ? 'Loading...' : 'View'}
                </button>
                <button
                  type="button"
                  onClick={() => openEdit(job)}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors"
                >
                  <Pencil className="w-3.5 h-3.5" />
                  Edit
                </button>
                <button
                  type="button"
                  onClick={() => setPendingDelete(job)}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-rose-200 text-xs font-semibold text-rose-700 hover:bg-rose-50 transition-colors ml-auto"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <ConfirmDialog
        isOpen={pendingDelete !== null}
        title="Delete Job Description?"
        description={
          pendingDelete
            ? `Are you sure you want to permanently delete "${pendingDelete.jobTitle}"?`
            : ''
        }
        warningText="Important: Deleting a job description also permanently deletes all associated analysis reports linked to it due to database cascading."
        confirmLabel="Delete Job & Associated Analyses"
        isConfirming={isDeleting}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setPendingDelete(null)}
      />
    </div>
  )
}
