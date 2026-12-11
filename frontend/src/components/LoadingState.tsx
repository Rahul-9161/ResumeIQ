import { Loader2 } from 'lucide-react'

interface LoadingStateProps {
  uploadProgress: number
}

export default function LoadingState({ uploadProgress }: LoadingStateProps) {
  const stageLabel =
    uploadProgress < 100
      ? `Uploading resume (${uploadProgress}%)...`
      : 'Extracting text, matching skills & computing ATS score...'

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
            {uploadProgress}% uploaded
          </span>
        </div>
        <div className="w-full h-2 rounded-full bg-indigo-100 overflow-hidden">
          <div
            className="h-full bg-indigo-600 transition-all duration-300 rounded-full"
            style={{ width: `${Math.max(uploadProgress, 12)}%` }}
          />
        </div>
        <p className="text-xs text-slate-600 mt-2">
          Running NLP parsing, semantic similarity (all-MiniLM-L6-v2), and ATS checks.
        </p>
      </div>
    </div>
  )
}
