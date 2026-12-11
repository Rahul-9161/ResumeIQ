import { Lightbulb } from 'lucide-react'

interface RecommendationsProps {
  recommendations: string[]
}

export default function Recommendations({ recommendations }: RecommendationsProps) {
  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
      <div className="flex items-center gap-2 mb-4">
        <div className="w-8 h-8 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center">
          <Lightbulb className="w-4 h-4" />
        </div>
        <div>
          <h2 className="text-base font-semibold text-slate-900">Actionable Recommendations</h2>
          <p className="text-xs text-slate-500">
            Grounded suggestions based strictly on observed resume and job requirement gaps
          </p>
        </div>
      </div>

      {recommendations.length > 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
          {recommendations.map((rec, index) => (
            <div
              key={`${index}-${rec.slice(0, 24)}`}
              className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 flex items-start gap-3"
            >
              <span className="w-6 h-6 rounded-full bg-indigo-600 text-white text-xs font-bold flex items-center justify-center shrink-0 mt-0.5">
                {index + 1}
              </span>
              <p className="text-sm text-slate-700 leading-relaxed">{rec}</p>
            </div>
          ))}
        </div>
      ) : (
        <p className="text-sm text-slate-500">No recommendations returned for this submission.</p>
      )}
    </div>
  )
}
