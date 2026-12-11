import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, Activity } from 'lucide-react'
import ErrorMessage from '@/components/ErrorMessage'
import JobDescriptionInput from '@/components/JobDescriptionInput'
import LoadingState from '@/components/LoadingState'
import ResumeUploader from '@/components/ResumeUploader'
import {
  analyzeResumeFull,
  checkHealth,
  MIN_JOB_DESCRIPTION_CHARS,
} from '@/services/analysisService'
import type { FullAnalysisResponse } from '@/types/analysis'

interface AnalyzerProps {
  onAnalysisComplete: (result: FullAnalysisResponse, fileName: string) => void
}

export default function Analyzer({ onAnalysisComplete }: AnalyzerProps) {
  const navigate = useNavigate()

  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [jobTitle, setJobTitle] = useState('')
  const [jobDescription, setJobDescription] = useState('')

  const [fileError, setFileError] = useState<string | null>(null)
  const [jdError, setJdError] = useState<string | null>(null)
  const [apiError, setApiError] = useState<string | null>(null)

  const [isSubmitting, setIsSubmitting] = useState(false)
  const [uploadProgress, setUploadProgress] = useState(0)

  const [serviceStatus, setServiceStatus] = useState<'checking' | 'ready' | 'offline'>('checking')

  useEffect(() => {
    let active = true
    checkHealth()
      .then((h) => {
        if (!active) return
        setServiceStatus(h.status === 'ok' && h.model_loaded ? 'ready' : 'checking')
      })
      .catch(() => {
        if (!active) return
        setServiceStatus('offline')
      })
    return () => {
      active = false
    }
  }, [])

  const validateForm = (): boolean => {
    let valid = true

    if (!selectedFile) {
      setFileError('Please upload a PDF or DOCX resume before running analysis.')
      valid = false
    } else {
      setFileError(null)
    }

    const trimmedJd = jobDescription.trim()
    if (!trimmedJd) {
      setJdError('Please paste a job description.')
      valid = false
    } else if (trimmedJd.length < MIN_JOB_DESCRIPTION_CHARS) {
      setJdError(
        `Job description must be at least ${MIN_JOB_DESCRIPTION_CHARS} characters (currently ${trimmedJd.length}).`
      )
      valid = false
    } else {
      setJdError(null)
    }

    return valid
  }

  const handleSubmit = async () => {
    if (isSubmitting) return
    setApiError(null)

    if (!validateForm() || !selectedFile) {
      return
    }

    setIsSubmitting(true)
    setUploadProgress(0)

    try {
      const result = await analyzeResumeFull({
        file: selectedFile,
        jobDescription,
        jobTitle,
        onUploadProgress: setUploadProgress,
      })

      onAnalysisComplete(result, selectedFile.name)
      navigate('/results')
    } catch (err) {
      const message =
        err instanceof Error
          ? err.message
          : 'Unable to complete resume analysis. Please try again.'
      setApiError(message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
            ATS Resume Analyzer
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Upload your resume and paste the target job description to calculate ATS compatibility.
          </p>
        </div>

        <div
          className={`inline-flex items-center gap-2 self-start sm:self-auto px-3 py-1.5 rounded-full text-xs font-medium border ${
            serviceStatus === 'ready'
              ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
              : serviceStatus === 'offline'
              ? 'bg-amber-50 text-amber-800 border-amber-200'
              : 'bg-slate-100 text-slate-600 border-slate-200'
          }`}
        >
          <Activity className="w-3.5 h-3.5" />
          <span>
            {serviceStatus === 'ready'
              ? 'AI Engine Connected'
              : serviceStatus === 'offline'
              ? 'AI Engine Unreachable'
              : 'Checking AI Engine...'}
          </span>
        </div>
      </div>

      {apiError && (
        <ErrorMessage
          message={apiError}
          onRetry={handleSubmit}
          onDismiss={() => setApiError(null)}
        />
      )}

      {isSubmitting && <LoadingState uploadProgress={uploadProgress} />}

      <form
        onSubmit={(e) => {
          e.preventDefault()
          void handleSubmit()
        }}
        noValidate
        className="space-y-6"
      >
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-stretch">
          <ResumeUploader
            selectedFile={selectedFile}
            onFileSelect={(file) => {
              setSelectedFile(file)
              if (file) setFileError(null)
              setApiError(null)
            }}
            validationError={fileError}
            onValidationError={setFileError}
            disabled={isSubmitting}
          />

          <JobDescriptionInput
            jobTitle={jobTitle}
            onJobTitleChange={setJobTitle}
            jobDescription={jobDescription}
            onJobDescriptionChange={(val) => {
              setJobDescription(val)
              if (val.trim().length >= MIN_JOB_DESCRIPTION_CHARS) {
                setJdError(null)
              }
              setApiError(null)
            }}
            validationError={jdError}
            disabled={isSubmitting}
          />
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <p className="text-xs text-slate-500">
            Submits directly to <code className="font-mono text-slate-700">POST /api/v1/analyze/full</code>.
            Your file is processed in memory and not stored.
          </p>
          <button
            type="submit"
            disabled={isSubmitting}
            className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 transition-colors shadow-sm disabled:opacity-60 disabled:cursor-not-allowed shrink-0"
          >
            {isSubmitting ? 'Analyzing Resume...' : 'Analyze Resume'}
            <ArrowRight className="w-4 h-4" />
          </button>
        </div>
      </form>
    </div>
  )
}
