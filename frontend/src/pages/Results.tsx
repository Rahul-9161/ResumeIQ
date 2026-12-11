import { Link } from 'react-router-dom'
import {
  ArrowLeft,
  Award,
  Briefcase,
  FileSearch,
  FolderGit2,
  GraduationCap,
  Mail,
  Phone,
  User,
} from 'lucide-react'
import Recommendations from '@/components/Recommendations'
import ScoreBreakdown from '@/components/ScoreBreakdown'
import ScoreCard from '@/components/ScoreCard'
import SkillsSection from '@/components/SkillsSection'
import type { FullAnalysisResponse } from '@/types/analysis'

interface ResultsProps {
  result: FullAnalysisResponse | null
  fileName: string | null
}

export default function Results({ result, fileName }: ResultsProps) {
  if (!result) {
    return (
      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-16">
        <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center shadow-sm">
          <div className="w-12 h-12 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center mx-auto mb-4">
            <FileSearch className="w-6 h-6" />
          </div>
          <h1 className="text-xl font-bold text-slate-900">No Analysis Results Yet</h1>
          <p className="text-sm text-slate-600 mt-2 max-w-md mx-auto">
            Upload a PDF or DOCX resume and paste a job description in the analyzer to view your
            real ATS score, skill gaps, and recommendations.
          </p>
          <Link
            to="/analyze"
            className="mt-6 inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 transition-colors"
          >
            Go to Analyzer
          </Link>
        </div>
      </div>
    )
  }

  const { resume, job } = result

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
            ATS Compatibility Report
          </p>
          <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight mt-0.5">
            {job.job_title ? `Analysis for ${job.job_title}` : 'Resume Analysis Results'}
          </h1>
          {fileName && (
            <p className="text-xs text-slate-500 mt-1">
              Source file: <span className="font-medium text-slate-700">{fileName}</span>
            </p>
          )}
        </div>

        <Link
          to="/analyze"
          className="inline-flex items-center gap-2 self-start sm:self-auto px-4 py-2.5 rounded-xl bg-white border border-slate-300 text-slate-700 text-sm font-semibold hover:bg-slate-50 transition-colors shadow-sm"
        >
          <ArrowLeft className="w-4 h-4" />
          Analyze Another Resume
        </Link>
      </div>

      {/* Top Row: Overall Score + Score Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-stretch">
        <ScoreCard
          overallScore={result.overall_score}
          atsTotal={result.ats_score.total}
          semanticScore={result.semantic_score}
          skillMatchRate={result.skill_gap.match_rate}
          hasRequiredSkills={
            result.skill_gap.matching.length > 0 || result.skill_gap.missing.length > 0
          }
        />
        <ScoreBreakdown atsScore={result.ats_score} semanticScore={result.semantic_score} />
      </div>

      {/* Skills Gap */}
      <SkillsSection skillGap={result.skill_gap} preferredSkills={result.preferred_skills} />

      {/* Recommendations */}
      <Recommendations recommendations={result.recommendations} />

      {/* Analysis Summary: Extracted Resume Info & Parsed Job Metadata */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Candidate Profile + Experience + Education + Projects */}
        <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-6">
          <div className="border-b border-slate-100 pb-4">
            <h2 className="text-base font-semibold text-slate-900">
              Extracted Resume Summary
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Information parsed directly from your document (missing fields remain blank rather than invented)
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
                        <p className="text-slate-600 mt-0.5">
                          {proj.technologies.join(', ')}
                        </p>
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

        {/* Parsed Job Requirements */}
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
                {job.job_title || 'Not specified'}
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
                {job.certifications.length > 0
                  ? job.certifications.join(', ')
                  : 'None listed'}
              </dd>
            </div>
          </dl>
        </div>
      </div>
    </div>
  )
}
