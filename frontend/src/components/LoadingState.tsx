import { Loader2 } from 'lucide-react'
import type { AnalysisStage } from '@/services/analysisService'

interface LoadingStateProps {
  stage?: AnalysisStage | null
  uploadProgress: number
}

export default function LoadingState({ stage = 'uploading', uploadProgress }: LoadingStateProps) {
  let stageLabel = 'Extracting text, matching skills & computing ATS score...'
  let progressPercent = Math.max(uploadProgress, 12)
  let progressBadge = `${uploadProgress}% uploaded`

  if (stage === 'uploading') {
    stageLabel =
      uploadProgress < 100
        ? `Uploading resume (${uploadProgress}%)...`
        : 'Saving resume to your workspace...'
  } else if (stage === 'saving_job') {
    stageLabel = 'Saving job description...'
    progressPercent = 100
    progressBadge = 'Step 2 of 3'
  } else if (stage === 'analyzing') {
    stageLabel = 'Running ATS, skill-gap & semantic analysis...'
    progressPercent = 100
    progressBadge = 'Step 3 of 3'
  }

  return (
    <div
      aria-live="polite"
      className="rounded-2xl border border-indigo-200 bg-indigo-50/60 p-6 flex flex-col sm:flex-row items-center gap-5"
    >
      <div className="w-11 h-11 rounded-xl bg-indigo-600 text-white flex items-center justify-center shrink-0 shadow-sm">
        <Loader2 className="w-6 h-6 animate-spin" />
      </div>

      <div className="flex-1 w-full">
        <div className="flex items-center justify-between gap-2 mb-1.5">
          <p className="text-sm font-semibold text-slate-900">{stageLabel}</p>
          <span className="text-xs font-medium text-indigo-700 tabular-nums">
            {progressBadge}
          </span>
        </div>
        <div className="w-full h-2 rounded-full bg-indigo-100 overflow-hidden">
          <div
            className="h-full bg-indigo-600 transition-all duration-300 rounded-full"
            style={{ width: `${progressPercent}%` }}
          />
        </div>
        <p className="text-xs text-slate-600 mt-2">
          Orchestrating secure storage via Spring Boot and NLP evaluation (all-MiniLM-L6-v2).
        </p>
      </div>
    </div>
  )
}
