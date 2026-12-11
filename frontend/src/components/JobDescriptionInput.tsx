import { Eraser } from 'lucide-react'
import { MIN_JOB_DESCRIPTION_CHARS } from '@/services/analysisService'

interface JobDescriptionInputProps {
  jobTitle: string
  onJobTitleChange: (val: string) => void
  jobDescription: string
  onJobDescriptionChange: (val: string) => void
  validationError: string | null
  disabled?: boolean
}

export default function JobDescriptionInput({
  jobTitle,
  onJobTitleChange,
  jobDescription,
  onJobDescriptionChange,
  validationError,
  disabled = false,
}: JobDescriptionInputProps) {
  const trimmedLen = jobDescription.trim().length
  const meetsMinLength = trimmedLen >= MIN_JOB_DESCRIPTION_CHARS

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm flex flex-col h-full">
      <div className="flex items-center justify-between gap-2 mb-4">
        <div>
          <label
            htmlFor="job-description-input"
            className="text-base font-semibold text-slate-900 block"
          >
            2. Job Description
          </label>
          <p className="text-xs text-slate-500 mt-0.5">
            Paste the full role requirements &amp; preferred qualifications
          </p>
        </div>

        {jobDescription.length > 0 && (
          <button
            type="button"
            disabled={disabled}
            onClick={() => onJobDescriptionChange('')}
            className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-slate-800 px-2.5 py-1 rounded-md hover:bg-slate-100 transition-colors disabled:opacity-50"
          >
            <Eraser className="w-3.5 h-3.5" />
            Clear
          </button>
        )}
      </div>

      <div className="mb-3">
        <label htmlFor="job-title-input" className="sr-only">
          Target Job Title (optional)
        </label>
        <input
          id="job-title-input"
          type="text"
          value={jobTitle}
          onChange={(e) => onJobTitleChange(e.target.value)}
          disabled={disabled}
          placeholder="Optional target job title (e.g., Senior Backend Engineer)"
          className="w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-500 disabled:bg-slate-100"
        />
      </div>

      <textarea
        id="job-description-input"
        value={jobDescription}
        onChange={(e) => onJobDescriptionChange(e.target.value)}
        disabled={disabled}
        rows={8}
        placeholder="Paste the job description here (e.g., Responsibilities, Required Skills: Python, FastAPI, PostgreSQL, Docker, AWS, 5+ years experience...)"
        className={`flex-1 w-full rounded-xl border bg-slate-50/50 p-3.5 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:bg-white transition-colors resize-y min-h-[168px] disabled:opacity-60 ${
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
    </div>
  )
}
