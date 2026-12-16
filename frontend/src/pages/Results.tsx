import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  Award,
  Briefcase,
  Calendar,
  FileSearch,
  FolderGit2,
  GraduationCap,
  History,
  Loader2,
  Mail,
  Phone,
  User,
} from 'lucide-react'
import ErrorMessage from '@/components/ErrorMessage'
import Recommendations from '@/components/Recommendations'
import ScoreBreakdown from '@/components/ScoreBreakdown'
import ScoreCard from '@/components/ScoreCard'
import SkillsSection from '@/components/SkillsSection'
import { getAnalysisById } from '@/services/analysisService'
import { ApiClientError } from '@/services/api'
import type { AnalysisResponse, FullAnalysisResponse } from '@/types/analysis'

export interface CachedAnalysisMeta {
  id: string
  resumeId: string
  jobDescriptionId: string
  createdAt?: string
  jobTitle?: string
}

interface ResultsProps {
  result: FullAnalysisResponse | null
  fileName: string | null
  cachedMeta?: CachedAnalysisMeta | null
  onInvalidateCache?: (analysisId: string) => void
}

interface LoadErrorState {
  message: string
  status?: number
  retryable: boolean
}

export default function Results({
  result,
  fileName,
  cachedMeta = null,
  onInvalidateCache,
}: ResultsProps) {
  const { id } = useParams<{ id?: string }>()

  const [loadedAnalysis, setLoadedAnalysis] = useState<AnalysisResponse | null>(null)
  const [loading, setLoading] = useState(Boolean(id))
  const [loadError, setLoadError] = useState<LoadErrorState | null>(null)
  const [reloadNonce, setReloadNonce] = useState(0)

  useEffect(() => {
    if (!id) {
      setLoadedAnalysis(null)
      setLoading(false)
      setLoadError(null)
      return
    }

    let active = true
    setLoading(true)
    setLoadError(null)

    getAnalysisById(id)
      .then((data) => {
        if (!active) return
        setLoadedAnalysis(data)
        setLoading(false)
      })
      .catch((err) => {
        if (!active) return
        const status = err instanceof ApiClientError ? err.status : undefined
        const retryable = err instanceof ApiClientError ? err.retryable : true
        if (status === 404 || status === 400) {
          onInvalidateCache?.(id)
        }
        setLoadedAnalysis(null)
        setLoadError({
          status,
          retryable,
          message:
            status === 404 || status === 400
              ? 'This analysis report could not be found or is no longer accessible.'
              : err instanceof Error
              ? err.message
              : 'Unable to load this analysis report. Please try again.',
        })
        setLoading(false)
      })

    return () => {
      active = false
    }
  }, [id, reloadNonce, onInvalidateCache])

  if (id && loading) {
    return (
      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-16">
        <div
          aria-live="polite"
          className="bg-white rounded-2xl border border-slate-200 p-10 text-center shadow-sm space-y-3"
        >
          <Loader2 className="w-8 h-8 text-indigo-600 animate-spin mx-auto" />
          <h1 className="text-lg font-bold text-slate-900">Loading Analysis Report...</h1>
          <p className="text-sm text-slate-500">
            Retrieving your saved ATS score, skill gaps, and recommendations.
          </p>
        </div>
      </div>
    )
  }

  if (id && loadError) {
    const isNotFound = loadError.status === 404 || loadError.status === 400
    return (
      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-16 space-y-5">
        {isNotFound ? (
          <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center shadow-sm">
            <div className="w-12 h-12 rounded-xl bg-rose-50 text-rose-600 flex items-center justify-center mx-auto mb-4">
              <FileSearch className="w-6 h-6" />
            </div>
            <h1 className="text-xl font-bold text-slate-900">Analysis Report Not Found</h1>
            <p className="text-sm text-slate-600 mt-2 max-w-md mx-auto">
              {loadError.message}
            </p>
            <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
              <Link
                to="/history"
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 transition-colors"
              >
                <History className="w-4 h-4" />
                View Analysis History
              </Link>
              <Link
                to="/analyzer"
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-white border border-slate-300 text-slate-700 text-sm font-semibold hover:bg-slate-50 transition-colors"
              >
                New Analysis
              </Link>
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            <ErrorMessage
              message={loadError.message}
              onRetry={loadError.retryable ? () => setReloadNonce((n) => n + 1) : undefined}
            />
            <Link
              to="/history"
              className="inline-flex items-center gap-2 text-sm font-semibold text-indigo-600 hover:text-indigo-700"
            >
              <ArrowLeft className="w-4 h-4" />
              Back to Analysis History
            </Link>
          </div>
        )}
      </div>
    )
  }

  const activeResult = id ? loadedAnalysis?.analysisResult ?? null : result
  const activeFileName = id ? loadedAnalysis?.resumeFileName ?? null : fileName
  const activeJobTitle = id
    ? loadedAnalysis?.jobTitle || loadedAnalysis?.analysisResult.job.job_title
    : cachedMeta?.jobTitle || result?.job.job_title
  const activeCreatedAt = id ? loadedAnalysis?.createdAt : cachedMeta?.createdAt

  if (!activeResult) {
    return (
      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-16">
        <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center shadow-sm">
          <div className="w-12 h-12 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center mx-auto mb-4">
            <FileSearch className="w-6 h-6" />
          </div>
          <h1 className="text-xl font-bold text-slate-900">No Analysis Results Yet</h1>
          <p className="text-sm text-slate-600 mt-2 max-w-md mx-auto">
            Upload a PDF or DOCX resume and paste a job description in the analyzer, or select a
            saved report from your history.
          </p>
          <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
            <Link
              to="/analyzer"
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 transition-colors"
            >
              Go to Analyzer
            </Link>
            <Link
              to="/history"
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-white border border-slate-300 text-slate-700 text-sm font-semibold hover:bg-slate-50 transition-colors"
            >
              View History
            </Link>
          </div>
        </div>
      </div>
    )
  }

  const { resume, job } = activeResult
  const formattedCreatedAt = activeCreatedAt
    ? new Date(activeCreatedAt).toLocaleString()
    : null

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
            ATS Compatibility Report
          </p>
          <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight mt-0.5">
            {activeJobTitle ? `Analysis for ${activeJobTitle}` : 'Resume Analysis Results'}
          </h1>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500 mt-1.5">
            {activeFileName && (
              <span>
                Source file: <span className="font-medium text-slate-700">{activeFileName}</span>
              </span>
            )}
            {formattedCreatedAt && (
              <span className="inline-flex items-center gap-1">
                <Calendar className="w-3.5 h-3.5 text-slate-400" />
                {formattedCreatedAt}
              </span>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 self-start sm:self-auto">
          <Link
            to="/history"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white border border-slate-300 text-slate-700 text-sm font-semibold hover:bg-slate-50 transition-colors shadow-sm"
          >
            <History className="w-4 h-4" />
            History
          </Link>
          <Link
            to="/analyzer"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 transition-colors shadow-sm"
          >
            <ArrowLeft className="w-4 h-4" />
            Analyze Another Resume
          </Link>
        </div>
      </div>

      {/* Top Row: Overall Score + Score Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-stretch">
        <ScoreCard
          overallScore={activeResult.overall_score}
          atsTotal={activeResult.ats_score.total}
          semanticScore={activeResult.semantic_score}
          skillMatchRate={activeResult.skill_gap.match_rate}
          hasRequiredSkills={
            activeResult.skill_gap.matching.length > 0 || activeResult.skill_gap.missing.length > 0
          }
        />
        <ScoreBreakdown
          atsScore={activeResult.ats_score}
          semanticScore={activeResult.semantic_score}
        />
      </div>

      {/* Skills Gap */}
      <SkillsSection
        skillGap={activeResult.skill_gap}
        preferredSkills={activeResult.preferred_skills}
      />

      {/* Recommendations */}
      <Recommendations recommendations={activeResult.recommendations} />

      {/* Analysis Summary: Extracted Resume Info & Parsed Job Metadata */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-6">
          <div className="border-b border-slate-100 pb-4">
            <h2 className="text-base font-semibold text-slate-900">Extracted Resume Summary</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Information parsed directly from your document (missing fields remain blank rather
              than invented)
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-sm">
            <div className="rounded-lg bg-slate-50 border border-slate-200/80 p-3">
              <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
                <User className="w-3.5 h-3.5" /> Candidate Name
              </span>
              <p className="font-semibold text-slate-900 mt-1 truncate">
                {resume.full_name || 'Not detected'}
              </p>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200/80 p-3">
              <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
                <Mail className="w-3.5 h-3.5" /> Email
              </span>
              <p className="font-semibold text-slate-900 mt-1 truncate">
                {resume.email || 'Not detected'}
              </p>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200/80 p-3">
              <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
                <Phone className="w-3.5 h-3.5" /> Phone
              </span>
              <p className="font-semibold text-slate-900 mt-1 truncate">
                {resume.phone || 'Not detected'}
              </p>
            </div>
          </div>

          {resume.summary && (
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                Professional Summary
              </h3>
              <p className="text-sm text-slate-700 leading-relaxed bg-slate-50/70 rounded-xl p-3.5 border border-slate-200/70">
                {resume.summary}
              </p>
            </div>
          )}

          {resume.experience.length > 0 && (
            <div>
              <h3 className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2.5">
                <Briefcase className="w-3.5 h-3.5" /> Work Experience ({resume.experience.length})
              </h3>
              <div className="space-y-3">
                {resume.experience.map((exp, idx) => (
                  <div
                    key={`${exp.title || 'role'}-${idx}`}
                    className="rounded-xl border border-slate-200 p-3.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-sm font-semibold text-slate-900">
                        {exp.title || 'Role'}
                        {exp.company ? ` — ${exp.company}` : ''}
                      </p>
                      {(exp.start_date || exp.end_date) && (
                        <span className="text-xs text-slate-500">
                          {exp.start_date || ''}
                          {exp.start_date && exp.end_date ? ' – ' : ''}
                          {exp.end_date || ''}
                        </span>
                      )}
                    </div>
                    {exp.description && (
                      <p className="text-xs text-slate-600 mt-1.5 whitespace-pre-line leading-relaxed">
                        {exp.description}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {resume.education.length > 0 && (
              <div>
                <h3 className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                  <GraduationCap className="w-3.5 h-3.5" /> Education
                </h3>
                <div className="space-y-2">
                  {resume.education.map((edu, idx) => (
                    <div
                      key={`${edu.degree || 'edu'}-${idx}`}
                      className="rounded-lg border border-slate-200 p-3 text-xs"
                    >
                      <p className="font-semibold text-slate-900">
                        {edu.degree || 'Degree'}
                        {edu.year ? ` (${edu.year})` : ''}
                      </p>
                      {edu.institution && (
                        <p className="text-slate-600 mt-0.5">{edu.institution}</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {resume.projects.length > 0 && (
              <div>
                <h3 className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                  <FolderGit2 className="w-3.5 h-3.5" /> Projects
                </h3>
                <div className="space-y-2">
                  {resume.projects.map((proj, idx) => (
                    <div
                      key={`${proj.name || 'proj'}-${idx}`}
                      className="rounded-lg border border-slate-200 p-3 text-xs"
                    >
                      <p className="font-semibold text-slate-900">{proj.name || 'Project'}</p>
                      {proj.technologies.length > 0 && (
                        <p className="text-slate-600 mt-0.5">{proj.technologies.join(', ')}</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {resume.certifications.length > 0 && (
            <div>
              <h3 className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                <Award className="w-3.5 h-3.5" /> Resume Certifications
              </h3>
              <div className="flex flex-wrap gap-2">
                {resume.certifications.map((cert) => (
                  <span
                    key={cert}
                    className="px-2.5 py-1 rounded-md text-xs font-medium bg-slate-100 text-slate-700 border border-slate-200"
                  >
                    {cert}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4 h-fit">
          <div className="border-b border-slate-100 pb-4">
            <h2 className="text-base font-semibold text-slate-900">Parsed Job Profile</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Requirements extracted from your job description
            </p>
          </div>

          <dl className="space-y-3 text-sm">
            <div>
              <dt className="text-xs text-slate-500">Role Title</dt>
              <dd className="font-semibold text-slate-900 mt-0.5">
                {activeJobTitle || 'Not specified'}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Experience Level</dt>
              <dd className="font-semibold text-slate-900 mt-0.5">
                {job.experience_level || 'Not specified'}
                {job.experience_years != null ? ` (${job.experience_years}+ years)` : ''}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Employment Type</dt>
              <dd className="font-semibold text-slate-900 mt-0.5">
                {job.employment_type || 'Not specified'}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Education Requirements</dt>
              <dd className="text-slate-700 mt-1 text-xs">
                {job.education_requirements.length > 0
                  ? job.education_requirements.join(', ')
                  : 'Not explicitly specified'}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Requested Certifications</dt>
              <dd className="text-slate-700 mt-1 text-xs">
                {job.certifications.length > 0 ? job.certifications.join(', ') : 'None listed'}
              </dd>
            </div>
          </dl>
        </div>
      </div>
    </div>
  )
}
