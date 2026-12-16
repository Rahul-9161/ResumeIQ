import { Link } from 'react-router-dom'
import { useAuth } from '@/hooks/useAuth'
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Cpu,
  FileCheck2,
  Layers,
  Target,
  Upload,
} from 'lucide-react'

const FEATURES = [
  {
    icon: FileCheck2,
    title: 'PDF & DOCX Extraction',
    description:
      'Parses candidate contact details, work history, education, projects, and certifications without fabricating missing fields.',
  },
  {
    icon: Cpu,
    title: 'Semantic Similarity',
    description:
      'Evaluates deeper contextual alignment between your resume and the role using all-MiniLM-L6-v2 sentence embeddings.',
  },
  {
    icon: BarChart3,
    title: 'ATS Compatibility Score',
    description:
      'Transparent scoring across keyword overlap, formatting bullets, section completeness, and document length.',
  },
  {
    icon: Target,
    title: 'Skill Gap Detection',
    description:
      'Separates matched, missing required, and preferred skills while preserving technical tokens like C#, .NET, Go, and R.',
  },
]

const STEPS = [
  {
    step: '01',
    title: 'Upload Your Resume',
    description: 'Drop a PDF or DOCX resume (up to 10 MB). Signature and size validation run automatically.',
  },
  {
    step: '02',
    title: 'Paste the Job Description',
    description: 'Add the full role requirements and optional target job title so the parser extracts required vs. preferred skills.',
  },
  {
    step: '03',
    title: 'Review Score & Action Plan',
    description: 'Inspect your real ATS score, semantic match, skill gaps, and tailored improvement recommendations.',
  },
]

export default function Home() {
  const { isAuthenticated } = useAuth()

  return (
    <div className="bg-slate-50">
      {/* Hero Section */}
      <section className="bg-white border-b border-slate-200">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-16 sm:py-24 grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-50 border border-indigo-200 text-indigo-700 text-xs font-semibold">
              <span>ResumeIQ</span>
              <span className="text-indigo-300">•</span>
              <span>Your Resume. Your Career. Your Next Opportunity.</span>
            </div>

            <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-slate-900 leading-[1.12]">
              Make Your Resume ATS-Ready.
            </h1>

            <p className="text-base sm:text-lg text-slate-600 leading-relaxed max-w-2xl">
              Analyze your resume against any job description, discover skill gaps, and get
              actionable recommendations to improve your chances of getting shortlisted.
            </p>

            <div className="flex flex-wrap items-center gap-3.5 pt-2">
              <Link
                to={isAuthenticated ? '/dashboard' : '/register'}
                className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 transition-colors shadow-sm"
              >
                {isAuthenticated ? 'Go to Dashboard' : 'Get Started'}
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                to="/analyzer"
                className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-white border border-slate-300 text-slate-700 text-sm font-semibold hover:bg-slate-50 transition-colors"
              >
                <Upload className="w-4 h-4 text-slate-500" />
                Upload Resume
              </Link>
            </div>

            <div className="flex flex-wrap items-center gap-x-6 gap-y-2 pt-2 text-xs text-slate-500">
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                PDF &amp; DOCX supported
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                JWT-secured workspace
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                Real NLP &amp; transformer evaluation
              </span>
            </div>
          </div>

          {/* Workflow Preview Card */}
          <div className="lg:col-span-5">
            <div className="rounded-2xl border border-slate-200 bg-slate-50 p-6 shadow-sm space-y-4">
              <div className="flex items-center justify-between border-b border-slate-200 pb-3.5">
                <div className="flex items-center gap-2">
                  <Layers className="w-4 h-4 text-indigo-600" />
                  <span className="text-sm font-semibold text-slate-900">
                    Analysis Pipeline Overview
                  </span>
                </div>
                <span className="text-[11px] font-medium text-slate-500 bg-white px-2 py-0.5 rounded border border-slate-200">
                  ATS Analysis Engine
                </span>
              </div>

              <div className="space-y-3">
                {[
                  { label: 'Document Validation', detail: 'Size limit + PDF/DOCX signature check' },
                  { label: 'Structured Extraction', detail: 'Experience, education, skills & projects' },
                  { label: 'Semantic + ATS Scoring', detail: 'Embeddings + keyword & format metrics' },
                  { label: 'Skill Gap & Guidance', detail: 'Matched, missing & preferred skills breakdown' },
                ].map((item, idx) => (
                  <div
                    key={item.label}
                    className="rounded-xl bg-white border border-slate-200 px-4 py-3 flex items-start gap-3"
                  >
                    <span className="w-6 h-6 rounded-md bg-indigo-50 text-indigo-700 text-xs font-bold flex items-center justify-center shrink-0 mt-0.5">
                      {idx + 1}
                    </span>
                    <div>
                      <p className="text-sm font-semibold text-slate-900">{item.label}</p>
                      <p className="text-xs text-slate-500 mt-0.5">{item.detail}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Feature Highlights */}
      <section className="max-w-6xl mx-auto px-4 sm:px-6 py-16">
        <div className="max-w-2xl mb-10">
          <h2 className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
            Built for accurate ATS &amp; skill-gap insight
          </h2>
          <p className="text-sm sm:text-base text-slate-600 mt-2">
            Every metric shown in your report comes directly from parsing, embedding comparison,
            and structured requirement matching.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {FEATURES.map(({ icon: Icon, title, description }) => (
            <div
              key={title}
              className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm hover:border-slate-300 transition-colors"
            >
              <div className="w-10 h-10 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center mb-4">
                <Icon className="w-5 h-5" />
              </div>
              <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
              <p className="text-xs text-slate-600 leading-relaxed mt-2">{description}</p>
            </div>
          ))}
        </div>
      </section>

      {/* How It Works */}
      <section className="bg-white border-t border-slate-200">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-16">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-10">
            <div>
              <h2 className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
                How It Works
              </h2>
              <p className="text-sm sm:text-base text-slate-600 mt-2">
                Three steps from resume upload to an actionable ATS report.
              </p>
            </div>
            <Link
              to="/analyzer"
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-indigo-600 hover:text-indigo-700"
            >
              Open Analyzer
              <ArrowRight className="w-4 h-4" />
            </Link>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {STEPS.map((item) => (
              <div
                key={item.step}
                className="rounded-2xl border border-slate-200 bg-slate-50/70 p-6"
              >
                <span className="text-xs font-bold tracking-wider text-indigo-600 uppercase">
                  Step {item.step}
                </span>
                <h3 className="text-base font-semibold text-slate-900 mt-2">{item.title}</h3>
                <p className="text-sm text-slate-600 leading-relaxed mt-2">{item.description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>
    </div>
  )
}
