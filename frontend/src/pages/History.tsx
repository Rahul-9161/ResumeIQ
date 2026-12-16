import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  FileSearch,
  Loader2,
  PlusCircle,
  Trash2,
} from 'lucide-react'
import ConfirmDialog from '@/components/ConfirmDialog'
import ErrorMessage from '@/components/ErrorMessage'
import { deleteAnalysis, listAnalyses } from '@/services/analysisService'
import type { AnalysisSummaryResponse, PagedResponse } from '@/types/analysis'

interface HistoryProps {
  onAnalysisDeleted?: (analysisId: string) => void
}

const PAGE_SIZE = 20

function scoreBadgeClass(score: number): string {
  if (score >= 75) return 'bg-emerald-50 text-emerald-700 border-emerald-200'
  if (score >= 50) return 'bg-amber-50 text-amber-800 border-amber-200'
  return 'bg-rose-50 text-rose-700 border-rose-200'
}

export default function History({ onAnalysisDeleted }: HistoryProps) {
  const [page, setPage] = useState(0)
  const [data, setData] = useState<PagedResponse<AnalysisSummaryResponse> | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadNonce, setReloadNonce] = useState(0)

  const [pendingDelete, setPendingDelete] = useState<AnalysisSummaryResponse | null>(null)
  const [isDeleting, setIsDeleting] = useState(false)

  useEffect(() => {
    let active = true
    setLoading(true)
    setError(null)

    listAnalyses(page, PAGE_SIZE)
      .then((res) => {
        if (!active) return
        setData(res)
        setLoading(false)
      })
      .catch((err) => {
        if (!active) return
        setError(
          err instanceof Error
            ? err.message
            : 'Unable to load analysis history. Please try again.'
        )
        setLoading(false)
      })

    return () => {
      active = false
    }
  }, [page, reloadNonce])

  const handleConfirmDelete = async () => {
    if (!pendingDelete || isDeleting) return
    setIsDeleting(true)
    setError(null)

    const target = pendingDelete
    try {
      await deleteAnalysis(target.id)
      onAnalysisDeleted?.(target.id)
      setPendingDelete(null)

      if (data && data.content.length <= 1 && page > 0) {
        setPage((p) => Math.max(0, p - 1))
      } else {
        setReloadNonce((n) => n + 1)
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to delete the selected analysis report.'
      )
      setPendingDelete(null)
    } finally {
      setIsDeleting(false)
    }
  }

  const items = data?.content ?? []
  const totalElements = data?.totalElements ?? 0
  const totalPages = Math.max(1, data?.totalPages ?? 1)

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
            Analysis History
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Review past ATS reports, compare scores, or remove outdated analyses.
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
          <p className="text-sm font-semibold text-slate-700">Loading analysis history...</p>
        </div>
      ) : items.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center shadow-sm">
          <div className="w-12 h-12 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center mx-auto mb-4">
            <FileSearch className="w-6 h-6" />
          </div>
          <h2 className="text-lg font-bold text-slate-900">No Saved Analyses Found</h2>
          <p className="text-sm text-slate-600 mt-1.5 max-w-md mx-auto">
            Run an analysis in the ATS Analyzer to save reports and track your score over time.
          </p>
          <Link
            to="/analyzer"
            className="mt-5 inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 transition-colors"
          >
            Go to Analyzer
          </Link>
        </div>
      ) : (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
          {/* Desktop Table */}
          <div className="hidden md:block overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/70 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <th className="py-3.5 px-5">Resume</th>
                  <th className="py-3.5 px-4">Job Title</th>
                  <th className="py-3.5 px-4">Overall</th>
                  <th className="py-3.5 px-4">ATS</th>
                  <th className="py-3.5 px-4">Semantic</th>
                  <th className="py-3.5 px-4">Date</th>
                  <th className="py-3.5 px-5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-sm">
                {items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/60 transition-colors">
                    <td className="py-4 px-5 font-medium text-slate-900 max-w-[220px] truncate">
                      {item.resumeFileName}
                    </td>
                    <td className="py-4 px-4 text-slate-700 max-w-[220px] truncate">
                      {item.jobTitle || 'Untitled Role'}
                    </td>
                    <td className="py-4 px-4">
                      <span
                        className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-semibold border tabular-nums ${scoreBadgeClass(
                          item.overallScore
                        )}`}
                      >
                        {item.overallScore}/100
                      </span>
                    </td>
                    <td className="py-4 px-4 text-slate-600 tabular-nums">
                      {item.atsScore}/100
                    </td>
                    <td className="py-4 px-4 text-slate-600 tabular-nums">
                      {item.semanticScore.toFixed(1)}%
                    </td>
                    <td className="py-4 px-4 text-xs text-slate-500 whitespace-nowrap">
                      {new Date(item.createdAt).toLocaleString()}
                    </td>
                    <td className="py-4 px-5 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-2">
                        <Link
                          to={`/results/${item.id}`}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors"
                        >
                          <ExternalLink className="w-3.5 h-3.5" />
                          View Report
                        </Link>
                        <button
                          type="button"
                          onClick={() => setPendingDelete(item)}
                          aria-label={`Delete analysis for ${item.jobTitle || item.resumeFileName}`}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-rose-200 text-xs font-semibold text-rose-700 hover:bg-rose-50 transition-colors"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Mobile Cards */}
          <div className="md:hidden divide-y divide-slate-100">
            {items.map((item) => (
              <div key={item.id} className="p-4 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-slate-900 break-words">
                      {item.jobTitle || 'Untitled Role'}
                    </p>
                    <p className="text-xs text-slate-600 mt-0.5 break-all">
                      {item.resumeFileName}
                    </p>
                  </div>
                  <span
                    className={`px-2.5 py-0.5 rounded-full text-xs font-semibold border tabular-nums shrink-0 ${scoreBadgeClass(
                      item.overallScore
                    )}`}
                  >
                    {item.overallScore}/100
                  </span>
                </div>

                <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
                  <span>ATS: {item.atsScore}/100</span>
                  <span>Semantic: {item.semanticScore.toFixed(1)}%</span>
                  <span>{new Date(item.createdAt).toLocaleString()}</span>
                </div>

                <div className="flex items-center gap-2 pt-1">
                  <Link
                    to={`/results/${item.id}`}
                    className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <ExternalLink className="w-3.5 h-3.5" />
                    View Report
                  </Link>
                  <button
                    type="button"
                    onClick={() => setPendingDelete(item)}
                    className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg border border-rose-200 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    Delete
                  </button>
                </div>
              </div>
            ))}
          </div>

          {/* Pagination */}
          <div className="border-t border-slate-200 bg-slate-50/70 px-5 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-slate-600">
            <span>
              Page <strong className="text-slate-900">{page + 1}</strong> of{' '}
              <strong className="text-slate-900">{totalPages}</strong> • {totalElements} total{' '}
              {totalElements === 1 ? 'analysis' : 'analyses'}
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page === 0 || loading}
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 bg-white font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
                Previous
              </button>
              <button
                type="button"
                disabled={Boolean(data?.last) || loading}
                onClick={() => setPage((p) => p + 1)}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 bg-white font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                Next
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </div>
      )}

      <ConfirmDialog
        isOpen={pendingDelete !== null}
        title="Delete Analysis Report?"
        description={
          pendingDelete
            ? `Permanently delete the analysis report for "${pendingDelete.resumeFileName}" against "${pendingDelete.jobTitle || 'Untitled Role'}"?`
            : ''
        }
        confirmLabel="Delete Report"
        isConfirming={isDeleting}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setPendingDelete(null)}
      />
    </div>
  )
}
