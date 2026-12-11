import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { AtsScoreDetail } from '@/types/analysis'

interface ScoreBreakdownProps {
  atsScore: AtsScoreDetail
  semanticScore: number
}

function barColor(value: number): string {
  if (value >= 75) return '#10b981'
  if (value >= 50) return '#4f46e5'
  return '#f59e0b'
}

export default function ScoreBreakdown({ atsScore, semanticScore }: ScoreBreakdownProps) {
  const roundedSemantic = Number(semanticScore.toFixed(1))
  const metrics = [
    { name: 'Keyword Match', value: Math.round(atsScore.keyword_match), display: `${Math.round(atsScore.keyword_match)}%` },
    { name: 'Semantic Match', value: roundedSemantic, display: `${roundedSemantic.toFixed(1)}%` },
    { name: 'Format Score', value: Math.round(atsScore.format_score), display: `${Math.round(atsScore.format_score)}%` },
    { name: 'Section Score', value: Math.round(atsScore.section_score), display: `${Math.round(atsScore.section_score)}%` },
  ]

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm flex flex-col justify-between">
      <div className="flex items-center justify-between gap-2 mb-4">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Score Breakdown</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            ATS Structure &amp; Keyword Sub-score: <span className="font-semibold text-slate-700">{atsScore.total}/100</span>
          </p>
        </div>
      </div>

      <div className="h-44 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={metrics} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
            <XAxis
              dataKey="name"
              tick={{ fontSize: 11, fill: '#475569' }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              domain={[0, 100]}
              tick={{ fontSize: 11, fill: '#64748b' }}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip
              formatter={(value: number) => [`${value}%`, 'Score']}
              contentStyle={{
                borderRadius: '0.75rem',
                border: '1px solid #e2e8f0',
                fontSize: '12px',
              }}
            />
            <Bar dataKey="value" radius={[6, 6, 0, 0]} maxBarSize={44}>
              {metrics.map((entry) => (
                <Cell key={entry.name} fill={barColor(entry.value)} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 mt-4 pt-4 border-t border-slate-100">
        {metrics.map((m) => (
          <div key={m.name} className="rounded-lg bg-slate-50 px-3 py-2 border border-slate-200/70">
            <p className="text-[11px] text-slate-500 truncate">{m.name}</p>
            <p className="text-base font-bold text-slate-900 tabular-nums mt-0.5">{m.display}</p>
          </div>
        ))}
      </div>
      <p className="text-[11px] text-slate-500 mt-3">
        ATS sub-score combines Keyword Match (40%), Section Score (25%), Format Score (20%), and
        Document Length (15%). Semantic Match feeds directly into Overall ATS Score.
      </p>
    </div>
  )
}
