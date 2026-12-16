import { Eraser } from 'lucide-react'
import {
  MAX_JOB_DESCRIPTION_CHARS,
  MAX_JOB_TITLE_CHARS,
  MIN_JOB_DESCRIPTION_CHARS,
  MIN_JOB_TITLE_CHARS,
} from '@/services/jobService'
import type { JobDescriptionResponse } from '@/types/analysis'

export type JobInputMode = 'create' | 'saved'

interface JobDescriptionInputProps {
  jobTitle: string
  onJobTitleChange: (val: string) => void
  jobDescription: string
  onJobDescriptionChange: (val: string) => void
  jobTitleError?: string | null
  validationError: string | null
  disabled?: boolean
  mode?: JobInputMode
  onModeChange?: (mode: JobInputMode) => void
  savedJobs?: JobDescriptionResponse[]
  selectedSavedJobId?: string | null
  onSelectSavedJob?: (id: string) => void
  persistedJobId?: string | null
}

export default function JobDescriptionInput({
  jobTitle,
  onJobTitleChange,
  jobDescription,
  onJobDescriptionChange,
  jobTitleError = null,
  validationError,
  disabled = false,
  mode = 'create',
  onModeChange,
  savedJobs = [],
  selectedSavedJobId = null,
  onSelectSavedJob,
  persistedJobId = null,
}: JobDescriptionInputProps) {
  const trimmedTitleLen = jobTitle.trim().length
  const trimmedLen = jobDescription.trim().length
  const meetsMinLength = trimmedLen >= MIN_JOB_DESCRIPTION_CHARS
  const selectedSavedJob =
    savedJobs.find((item) => item.id === selectedSavedJobId) ?? null

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm flex flex-col h-full">
      <div className="flex items-center justify-between gap-2 mb-4">
        <div>
          <label
            htmlFor={mode === 'saved' ? 'saved-job-select' : 'job-description-input'}
            className="text-base font-semibold text-slate-900 block"
          >
            2. Job Description
          </label>
          <p className="text-xs text-slate-500 mt-0.5">
            Enter a target title &amp; job requirements or reuse a saved role
          </p>
        </div>

        {mode === 'create' && (jobDescription.length > 0 || jobTitle.length > 0) && (
          <button
            type="button"
            disabled={disabled}
            onClick={() => {
              onJobTitleChange('')
              onJobDescriptionChange('')
            }}
            className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-slate-800 px-2.5 py-1 rounded-md hover:bg-slate-100 transition-colors disabled:opacity-50"
          >
            <Eraser className="w-3.5 h-3.5" />
            Clear
          </button>
        )}
      </div>

      {savedJobs.length > 0 && onModeChange && (
        <div className="inline-flex rounded-lg bg-slate-100 p-1 mb-4 self-start" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'create'}
            disabled={disabled}
            onClick={() => onModeChange('create')}
            className={`px-3 py-1.5 rounded-md text-xs font-semibold transition-colors ${
              mode === 'create'
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Create New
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
            Use Saved ({savedJobs.length})
          </button>
        </div>
      )}

      {mode === 'saved' && savedJobs.length > 0 ? (
        <div className="flex-1 flex flex-col justify-between rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-4">
          <div>
            <label
              htmlFor="saved-job-select"
              className="block text-xs font-semibold text-slate-700 mb-2"
            >
              Choose a Saved Job Description
            </label>
            <select
              id="saved-job-select"
              value={selectedSavedJobId ?? ''}
              disabled={disabled}
              onChange={(e) => onSelectSavedJob?.(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 disabled:bg-slate-100"
            >
              <option value="">-- Select a job description --</option>
              {savedJobs.map((job) => (
                <option key={job.id} value={job.id}>
                  {job.jobTitle}
                </option>
              ))}
            </select>
          </div>

          {selectedSavedJob ? (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-4 space-y-1.5">
              <p className="text-sm font-semibold text-slate-900">
                {selectedSavedJob.jobTitle}
              </p>
              <p className="text-xs text-slate-600 line-clamp-4 whitespace-pre-line">
                {selectedSavedJob.description}
              </p>
            </div>
          ) : (
            <p className="text-xs text-slate-500">
              Select a saved job description from your workspace to reuse it.
            </p>
          )}

          {validationError && (
            <p role="alert" className="text-xs font-medium text-rose-600">
              {validationError}
            </p>
          )}
        </div>
      ) : (
        <>
          <div className="mb-3">
            <label
              htmlFor="job-title-input"
              className="block text-xs font-semibold text-slate-700 mb-1"
            >
              Target Job Title <span className="text-rose-600">*</span>
            </label>
            <input
              id="job-title-input"
              type="text"
              value={jobTitle}
              maxLength={MAX_JOB_TITLE_CHARS}
              onChange={(e) => onJobTitleChange(e.target.value)}
              disabled={disabled}
              placeholder={`Required (${MIN_JOB_TITLE_CHARS}–${MAX_JOB_TITLE_CHARS} chars, e.g., Senior Backend Engineer)`}
              className={`w-full rounded-lg border bg-white px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 disabled:bg-slate-100 ${
                jobTitleError
                  ? 'border-rose-400 focus:ring-rose-500/20 focus:border-rose-500'
                  : 'border-slate-300 focus:ring-indigo-500/30 focus:border-indigo-500'
              }`}
            />
            <div className="flex items-center justify-between gap-2 mt-1 text-xs">
              <span className={jobTitleError ? 'text-rose-600 font-medium' : 'text-slate-500'}>
                {jobTitleError ||
                  (persistedJobId
                    ? 'Job description saved to your workspace for retry.'
                    : `Minimum ${MIN_JOB_TITLE_CHARS} characters required.`)}
              </span>
              <span className="tabular-nums text-slate-400 shrink-0">
                {trimmedTitleLen}/{MAX_JOB_TITLE_CHARS}
              </span>
            </div>
          </div>

          <textarea
            id="job-description-input"
            value={jobDescription}
            maxLength={MAX_JOB_DESCRIPTION_CHARS}
            onChange={(e) => onJobDescriptionChange(e.target.value)}
            disabled={disabled}
            rows={7}
            placeholder="Paste the job description here (e.g., Responsibilities, Required Skills: Python, FastAPI, PostgreSQL, Docker, AWS, 5+ years experience...)"
            className={`flex-1 w-full rounded-xl border bg-slate-50/50 p-3.5 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:bg-white transition-colors resize-y min-h-[152px] disabled:opacity-60 ${
              validationError
                ? 'border-rose-400 focus:ring-rose-500/20 focus:border-rose-500'
                : 'border-slate-300 focus:ring-indigo-500/20 focus:border-indigo-500'
            }`}
          />

          <div className="flex items-center justify-between gap-2 mt-2.5 text-xs">
            <span className={validationError ? 'text-rose-600 font-medium' : 'text-slate-500'}>
              {validationError ||
                (meetsMinLength
                  ? 'Minimum length requirement met.'
                  : `Minimum ${MIN_JOB_DESCRIPTION_CHARS} characters required for accurate parsing.`)}
            </span>
            <span
              className={`tabular-nums font-medium shrink-0 ${
                meetsMinLength ? 'text-emerald-700' : 'text-slate-500'
              }`}
            >
              {trimmedLen} chars
            </span>
          </div>
        </>
      )}
    </div>
  )
}
