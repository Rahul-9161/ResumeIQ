interface ScoreCardProps {
  overallScore: number
  atsTotal: number
  semanticScore: number
  skillMatchRate: number
  hasRequiredSkills?: boolean
}

function getReadinessMeta(score: number): {
  label: string
  ringColor: string
  badgeClass: string
  summary: string
} {
  if (score >= 75) {
    return {
      label: 'Strong Match',
      ringColor: '#10b981',
      badgeClass: 'bg-emerald-50 text-emerald-700 border-emerald-200',
      summary: 'Your resume aligns well with both core skills and role language.',
    }
  }
  if (score >= 50) {
    return {
      label: 'Moderate Match',
      ringColor: '#f59e0b',
      badgeClass: 'bg-amber-50 text-amber-800 border-amber-200',
      summary: 'Solid foundation, with targeted skill and keyword opportunities to improve.',
    }
  }
  return {
    label: 'Needs Tailoring',
    ringColor: '#ef4444',
    badgeClass: 'bg-rose-50 text-rose-700 border-rose-200',
    summary: 'Significant skill or keyword gaps detected against this job description.',
  }
}

export default function ScoreCard({
  overallScore,
  atsTotal,
  semanticScore,
  skillMatchRate,
  hasRequiredSkills = true,
}: ScoreCardProps) {
  const clamped = Math.max(0, Math.min(100, overallScore))
  const radius = 54
  const circumference = 2 * Math.PI * radius
  const strokeDashoffset = circumference - (clamped / 100) * circumference
  const meta = getReadinessMeta(clamped)

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm flex flex-col justify-between">
      <div className="flex items-center justify-between gap-2 mb-4">
        <h2 className="text-base font-semibold text-slate-900">Overall ATS Score</h2>
        <span className={`text-xs font-semibold px-2.5 py-1 rounded-full border ${meta.badgeClass}`}>
          {meta.label}
        </span>
      </div>

      <div className="flex flex-col sm:flex-row items-center gap-6 my-2">
        <div className="relative w-36 h-36 flex items-center justify-center shrink-0">
          <svg
            className="w-36 h-36 -rotate-90"
            viewBox="0 0 128 128"
            role="img"
            aria-label={`Overall ATS score ${clamped} out of 100`}
          >
            <circle
              cx="64"
              cy="64"
              r={radius}
              fill="none"
              stroke="#e2e8f0"
              strokeWidth="10"
            />
            <circle
              cx="64"
              cy="64"
              r={radius}
              fill="none"
              stroke={meta.ringColor}
              strokeWidth="10"
              strokeLinecap="round"
              strokeDasharray={circumference}
              strokeDashoffset={strokeDashoffset}
              className="transition-all duration-700 ease-out"
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className="text-4xl font-extrabold text-slate-900 tabular-nums">
              {clamped}
            </span>
            <span className="text-xs font-medium text-slate-500">out of 100</span>
          </div>
        </div>

        <div className="space-y-3 text-center sm:text-left">
          <p className="text-sm text-slate-700 leading-relaxed">{meta.summary}</p>
          <div className="text-xs text-slate-500 space-y-1">
            <p>
              Weighted blend: <strong className="text-slate-700">50% ATS Structure &amp; Keywords</strong>{' '}
              ({atsTotal}/100), <strong className="text-slate-700">30% Semantic Fit</strong> (
              {semanticScore.toFixed(1)}%), <strong className="text-slate-700">20% Skill Match</strong> (
              {hasRequiredSkills
                ? `${Math.round(skillMatchRate * 100)}%`
                : '0% — no required skills detected'}
              ).
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
