import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  Award,
  BarChart3,
  Briefcase,
  FileText,
  History as HistoryIcon,
  Loader2,
  PlusCircle,
  TrendingUp,
} from 'lucide-react'
import ErrorMessage from '@/components/ErrorMessage'
import { listAnalyses } from '@/services/analysisService'
import { listJobDescriptions } from '@/services/jobService'
import { listResumes } from '@/services/resumeService'
import type { AnalysisSummaryResponse, PagedResponse } from '@/types/analysis'

function scoreBadgeClass(score: number): string {
  if (score >= 75) return 'bg-emerald-50 text-emerald-700 border-emerald-200'
  if (score >= 50) return 'bg-amber-50 text-amber-800 border-amber-200'
  return 'bg-rose-50 text-rose-700 border-rose-200'
}

export default function Dashboard() {
  const [analysesPage, setAnalysesPage] =
    useState<PagedResponse<AnalysisSummaryResponse> | null>(null)
  const [resumeCount, setResumeCount] = useState<number | null>(null)
  const [jobCount, setJobCount] = useState<number | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadNonce, setReloadNonce] = useState(0)

  useEffect(() => {
    let active = true
    setLoading(true)
    setError(null)

    Promise.all([listAnalyses(0, 100), listResumes(), listJobDescriptions()])
      .then(([pagedAnalyses, resumes, jobs]) => {
        if (!active) return
        setAnalysesPage(pagedAnalyses)
        setResumeCount(resumes.length)
        setJobCount(jobs.length)
        setLoading(false)
      })
      .catch((err) => {
        if (!active) return
        setError(
          err instanceof Error
            ? err.message
            : 'Unable to load dashboard overview. Please try again.'
        )
        setLoading(false)
      })

    return () => {
      active = false
    }
  }, [reloadNonce])

  const totalAnalyses = analysesPage?.totalElements ?? 0
  const allAnalysesLoaded = Boolean(analysesPage?.last)
  const loadedItems = analysesPage?.content ?? []
  const recentAnalyses = loadedItems.slice(0, 5)

  const averageScore =
    allAnalysesLoaded && loadedItems.length > 0
      ? Math.round(
          loadedItems.reduce((sum, item) => sum + item.overallScore, 0) /
            loadedItems.length
        )
      : null

  const highestScore =
    allAnalysesLoaded && loadedItems.length > 0
      ? Math.max(...loadedItems.map((item) => item.overallScore))
      : null

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
            Workspace Dashboard
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Track ATS scores, inspect recent evaluations, and manage your saved resumes and roles.
          </p>
        </div>

        <Link
          to="/analyzer"
          className="inline-flex items-center justify-center gap-2 self-start sm:self-auto px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 transition-colors shadow-sm"
        >
          <PlusCircle className="w-4 h-4" />
          New Analysis
        </Link>
      </div>

      {error && (
        <ErrorMessage
          message={error}
          onRetry={() => setReloadNonce((n) => n + 1)}
          onDismiss={() => setError(null)}
        />
      )}

      {loading ? (
        <div
          aria-live="polite"
          className="bg-white rounded-2xl border border-slate-200 p-10 text-center shadow-sm space-y-3"
        >
          <Loader2 className="w-8 h-8 text-indigo-600 animate-spin mx-auto" />
          <p className="text-sm font-semibold text-slate-700">Loading workspace metrics...</p>
        </div>
      ) : (
        <>
          {/* Statistics Row */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Total Analyses
                </p>
                <div className="w-9 h-9 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
                  <BarChart3 className="w-5 h-5" />
                </div>
              </div>
              <p className="text-3xl font-extrabold text-slate-900 tabular-nums mt-3">
                {totalAnalyses}
              </p>
              <p className="text-xs text-slate-500 mt-1">
                Saved ATS reports across your account
              </p>
            </div>

            <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Average ATS Score
                </p>
                <div className="w-9 h-9 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center">
                  <TrendingUp className="w-5 h-5" />
                </div>
              </div>
              <p className="text-3xl font-extrabold text-slate-900 tabular-nums mt-3">
                {averageScore !== null ? `${averageScore}/100` : '—'}
              </p>
              <p className="text-xs text-slate-500 mt-1">
                {totalAnalyses === 0
                  ? 'Run an analysis to see your average score.'
                  : allAnalysesLoaded
                  ? `Calculated across all ${totalAnalyses} saved analyses`
                  : 'View History for complete statistics.'}
              </p>
            </div>

            <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Highest ATS Score
                </p>
                <div className="w-9 h-9 rounded-xl bg-amber-50 text-amber-600 flex items-center justify-center">
                  <Award className="w-5 h-5" />
                </div>
              </div>
              <p className="text-3xl font-extrabold text-slate-900 tabular-nums mt-3">
                {highestScore !== null ? `${highestScore}/100` : '—'}
              </p>
              <p className="text-xs text-slate-500 mt-1">
                {totalAnalyses === 0
                  ? 'Run an analysis to track your personal best.'
                  : allAnalysesLoaded
                  ? 'Top overall match achieved so far'
                  : 'View History for complete statistics.'}
              </p>
            </div>
          </div>

          {/* Quick Links */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Link
              to="/analyzer"
              className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm hover:border-indigo-300 transition-colors flex items-center justify-between gap-3"
            >
              <div>
                <p className="text-sm font-semibold text-slate-900">Run Analyzer</p>
                <p className="text-xs text-slate-500 mt-0.5">Score a resume against a role</p>
              </div>
              <ArrowRight className="w-4 h-4 text-indigo-600 shrink-0" />
            </Link>

            <Link
              to="/history"
              className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm hover:border-indigo-300 transition-colors flex items-center justify-between gap-3"
            >
              <div>
                <p className="text-sm font-semibold text-slate-900">Analysis History</p>
                <p className="text-xs text-slate-500 mt-0.5">{totalAnalyses} saved reports</p>
              </div>
              <HistoryIcon className="w-4 h-4 text-slate-500 shrink-0" />
            </Link>

            <Link
              to="/resumes"
              className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm hover:border-indigo-300 transition-colors flex items-center justify-between gap-3"
            >
              <div>
                <p className="text-sm font-semibold text-slate-900">Resume Library</p>
                <p className="text-xs text-slate-500 mt-0.5">
                  {resumeCount !== null ? `${resumeCount} uploaded` : 'Manage uploads'}
                </p>
              </div>
              <FileText className="w-4 h-4 text-slate-500 shrink-0" />
            </Link>

            <Link
              to="/jobs"
              className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm hover:border-indigo-300 transition-colors flex items-center justify-between gap-3"
            >
              <div>
                <p className="text-sm font-semibold text-slate-900">Job Descriptions</p>
                <p className="text-xs text-slate-500 mt-0.5">
                  {jobCount !== null ? `${jobCount} saved roles` : 'Manage job specs'}
                </p>
              </div>
              <Briefcase className="w-4 h-4 text-slate-500 shrink-0" />
            </Link>
          </div>

          {/* Recent Analyses */}
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
            <div className="flex items-center justify-between gap-4 pb-4 border-b border-slate-100">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Recent Analyses</h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Latest ATS compatibility evaluations
                </p>
              </div>
              {totalAnalyses > 0 && (
                <Link
                  to="/history"
                  className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:text-indigo-700"
                >
                  View All
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              )}
            </div>

            {recentAnalyses.length === 0 ? (
              <div className="py-10 text-center space-y-3">
                <p className="text-sm font-semibold text-slate-800">No saved analyses yet</p>
                <p className="text-xs text-slate-500 max-w-md mx-auto">
                  Upload your resume and paste a target job description to generate your first ATS
                  compatibility report.
                </p>
                <Link
                  to="/analyzer"
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 transition-colors"
                >
                  Start First Analysis
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
            ) : (
              <div className="divide-y divide-slate-100">
                {recentAnalyses.map((item) => (
                  <div
                    key={item.id}
                    className="py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                  >
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-slate-900 truncate">
                        {item.jobTitle || 'Untitled Role'}
                      </p>
                      <p className="text-xs text-slate-500 mt-0.5 truncate">
                        {item.resumeFileName} • {new Date(item.createdAt).toLocaleString()}
                      </p>
                    </div>

                    <div className="flex items-center gap-3 shrink-0">
                      <span
                        className={`px-2.5 py-1 rounded-full text-xs font-semibold border tabular-nums ${scoreBadgeClass(
                          item.overallScore
                        )}`}
                      >
                        Score: {item.overallScore}/100
                      </span>
                      <Link
                        to={`/results/${item.id}`}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors"
                      >
                        View Report
                      </Link>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  )
}
