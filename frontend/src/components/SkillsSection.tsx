import { AlertTriangle, CheckCircle2, PlusCircle, Sparkles } from 'lucide-react'
import type { PreferredSkillsDetail, SkillGapDetail } from '@/types/analysis'

interface SkillsSectionProps {
  skillGap: SkillGapDetail
  preferredSkills: PreferredSkillsDetail
}

export default function SkillsSection({ skillGap, preferredSkills }: SkillsSectionProps) {
  const hasRequiredSkills = skillGap.matching.length > 0 || skillGap.missing.length > 0
  const matchPercent = Math.round(skillGap.match_rate * 100)

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-4 border-b border-slate-100">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Skills Gap Analysis</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Direct comparison of extracted resume skills against required &amp; preferred job skills
          </p>
        </div>
        {hasRequiredSkills ? (
          <span className="inline-flex items-center self-start sm:self-auto px-3 py-1 rounded-full text-xs font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200 tabular-nums">
            Required Skill Coverage: {matchPercent}%
          </span>
        ) : (
          <span className="inline-flex items-center self-start sm:self-auto px-3 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-600 border border-slate-200">
            No Required Skills Detected
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Matched Skills */}
        <div className="rounded-xl border border-emerald-200/80 bg-emerald-50/30 p-4">
          <div className="flex items-center gap-2 mb-3">
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
            <h3 className="text-sm font-semibold text-slate-900">
              Matched Required Skills ({skillGap.matching.length})
            </h3>
          </div>
          {!hasRequiredSkills ? (
            <p className="text-xs text-slate-600">
              No required skills were detected in the job description. Try providing a more detailed job description.
            </p>
          ) : skillGap.matching.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {skillGap.matching.map((skill) => (
                <span
                  key={skill}
                  className="px-2.5 py-1 rounded-md text-xs font-medium bg-emerald-100/80 text-emerald-800 border border-emerald-200"
                >
                  {skill}
                </span>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500">
              None of the detected required skills matched your resume.
            </p>
          )}
        </div>

        {/* Missing Required Skills */}
        <div
          className={`rounded-xl border p-4 ${
            !hasRequiredSkills
              ? 'border-slate-200 bg-slate-50/60'
              : skillGap.missing.length > 0
              ? 'border-rose-200/80 bg-rose-50/30'
              : 'border-emerald-200/80 bg-emerald-50/30'
          }`}
        >
          <div className="flex items-center gap-2 mb-3">
            <AlertTriangle
              className={`w-4 h-4 ${
                !hasRequiredSkills
                  ? 'text-slate-400'
                  : skillGap.missing.length > 0
                  ? 'text-rose-600'
                  : 'text-emerald-600'
              }`}
            />
            <h3 className="text-sm font-semibold text-slate-900">
              Missing Required Skills ({skillGap.missing.length})
            </h3>
          </div>
          {!hasRequiredSkills ? (
            <p className="text-xs text-slate-600">
              No required skills were detected in the job description. Try providing a more detailed job description.
            </p>
          ) : skillGap.missing.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {skillGap.missing.map((skill) => (
                <span
                  key={skill}
                  className="px-2.5 py-1 rounded-md text-xs font-medium bg-rose-100/80 text-rose-800 border border-rose-200"
                >
                  {skill}
                </span>
              ))}
            </div>
          ) : (
            <p className="text-xs text-emerald-700 font-medium">
              All detected required skills are present in your resume.
            </p>
          )}
        </div>
      </div>

      {/* Preferred & Additional Skills */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-2">
        <div>
          <div className="flex items-center gap-2 mb-2.5">
            <Sparkles className="w-4 h-4 text-indigo-600" />
            <h3 className="text-sm font-semibold text-slate-900">
              Preferred Skills ({preferredSkills.preferred_skills.length})
            </h3>
          </div>
          {preferredSkills.preferred_skills.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {preferredSkills.matching.map((skill) => (
                <span
                  key={`pref-match-${skill}`}
                  className="px-2.5 py-1 rounded-md text-xs font-medium bg-indigo-50 text-indigo-700 border border-indigo-200"
                >
                  ✓ {skill}
                </span>
              ))}
              {preferredSkills.missing.map((skill) => (
                <span
                  key={`pref-miss-${skill}`}
                  className="px-2.5 py-1 rounded-md text-xs font-medium bg-slate-100 text-slate-600 border border-slate-200"
                >
                  {skill}
                </span>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500">
              No separate preferred skills section detected in the job description.
            </p>
          )}
        </div>

        <div>
          <div className="flex items-center gap-2 mb-2.5">
            <PlusCircle className="w-4 h-4 text-slate-500" />
            <h3 className="text-sm font-semibold text-slate-900">
              Additional Resume Skills ({skillGap.additional.length})
            </h3>
          </div>
          {skillGap.additional.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {skillGap.additional.map((skill) => (
                <span
                  key={skill}
                  className="px-2.5 py-1 rounded-md text-xs font-medium bg-slate-100 text-slate-700 border border-slate-200"
                >
                  {skill}
                </span>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500">
              No additional skills beyond job requirements detected.
            </p>
          )}
        </div>
      </div>
    </div>
  )
}
