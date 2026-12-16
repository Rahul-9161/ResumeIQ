import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { Activity, ArrowRight } from 'lucide-react'
import ErrorMessage from '@/components/ErrorMessage'
import JobDescriptionInput, { type JobInputMode } from '@/components/JobDescriptionInput'
import LoadingState from '@/components/LoadingState'
import ResumeUploader, { type ResumeInputMode } from '@/components/ResumeUploader'
import {
  checkBackendHealth,
  runAnalysisWorkflow,
  type AnalysisStage,
} from '@/services/analysisService'
import { ApiClientError } from '@/services/api'
import {
  listJobDescriptions,
  MAX_JOB_TITLE_CHARS,
  MIN_JOB_DESCRIPTION_CHARS,
  MIN_JOB_TITLE_CHARS,
} from '@/services/jobService'
import { listResumes } from '@/services/resumeService'
import type {
  AnalysisResponse,
  JobDescriptionResponse,
  ResumeResponse,
} from '@/types/analysis'

interface AnalyzerLocationState {
  resumeId?: string
  jobId?: string
}

interface AnalyzerProps {
  onAnalysisComplete: (analysis: AnalysisResponse) => void
}

export default function Analyzer({ onAnalysisComplete }: AnalyzerProps) {
  const navigate = useNavigate()
  const location = useLocation()
  const preselectedState = location.state as AnalyzerLocationState | null

  const [resumeMode, setResumeMode] = useState<ResumeInputMode>(
    preselectedState?.resumeId ? 'saved' : 'upload'
  )
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [savedResumes, setSavedResumes] = useState<ResumeResponse[]>([])
  const [selectedSavedResumeId, setSelectedSavedResumeId] = useState<string | null>(
    preselectedState?.resumeId ?? null
  )
  const [uploadedResumeId, setUploadedResumeId] = useState<string | null>(null)

  const [jobMode, setJobMode] = useState<JobInputMode>(
    preselectedState?.jobId ? 'saved' : 'create'
  )
  const [jobTitle, setJobTitle] = useState('')
  const [jobDescription, setJobDescription] = useState('')
  const [savedJobs, setSavedJobs] = useState<JobDescriptionResponse[]>([])
  const [selectedSavedJobId, setSelectedSavedJobId] = useState<string | null>(
    preselectedState?.jobId ?? null
  )
  const [createdJobId, setCreatedJobId] = useState<string | null>(null)

  const [fileError, setFileError] = useState<string | null>(null)
  const [jobTitleError, setJobTitleError] = useState<string | null>(null)
  const [jdError, setJdError] = useState<string | null>(null)
  const [apiError, setApiError] = useState<string | null>(null)

  const [isSubmitting, setIsSubmitting] = useState(false)
  const [activeStage, setActiveStage] = useState<AnalysisStage | null>(null)
  const [uploadProgress, setUploadProgress] = useState(0)

  const [serviceStatus, setServiceStatus] = useState<'checking' | 'ready' | 'offline'>('checking')

  useEffect(() => {
    const incoming = location.state as AnalyzerLocationState | null
    if (incoming?.resumeId) {
      setResumeMode('saved')
      setSelectedSavedResumeId(incoming.resumeId)
      setUploadedResumeId(null)
    }
    if (incoming?.jobId) {
      setJobMode('saved')
      setSelectedSavedJobId(incoming.jobId)
      setCreatedJobId(null)
    }
  }, [location.state])

  useEffect(() => {
    let active = true

    checkBackendHealth()
      .then((h) => {
        if (!active) return
        setServiceStatus(h.status?.toUpperCase() === 'UP' ? 'ready' : 'checking')
      })
      .catch(() => {
        if (!active) return
        setServiceStatus('offline')
      })

    listResumes()
      .then((items) => {
        if (active) setSavedResumes(items)
      })
      .catch(() => {
        // Non-blocking: user can still upload a new resume
      })

    listJobDescriptions()
      .then((items) => {
        if (active) setSavedJobs(items)
      })
      .catch(() => {
        // Non-blocking: user can still create a new job description
      })

    return () => {
      active = false
    }
  }, [])

  const validateForm = (): boolean => {
    let valid = true

    if (resumeMode === 'saved') {
      if (!selectedSavedResumeId) {
        setFileError('Please select a saved resume or switch to Upload New.')
        valid = false
      } else {
        setFileError(null)
      }
    } else if (!selectedFile && !uploadedResumeId) {
      setFileError('Please upload a PDF or DOCX resume before running analysis.')
      valid = false
    } else {
      setFileError(null)
    }

    if (jobMode === 'saved') {
      setJobTitleError(null)
      if (!selectedSavedJobId) {
        setJdError('Please select a saved job description or switch to Create New.')
        valid = false
      } else {
        setJdError(null)
      }
    } else {
      const trimmedTitle = jobTitle.trim()
      if (!trimmedTitle) {
        setJobTitleError('Target job title is required.')
        valid = false
      } else if (trimmedTitle.length < MIN_JOB_TITLE_CHARS) {
        setJobTitleError(`Job title must be at least ${MIN_JOB_TITLE_CHARS} characters.`)
        valid = false
      } else if (jobTitle.length > MAX_JOB_TITLE_CHARS) {
        setJobTitleError(`Job title must not exceed ${MAX_JOB_TITLE_CHARS} characters.`)
        valid = false
      } else {
        setJobTitleError(null)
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
    }

    return valid
  }

  const handleSubmit = async () => {
    if (isSubmitting) return
    setApiError(null)

    if (!validateForm()) {
      return
    }

    const existingResumeId =
      resumeMode === 'saved' ? selectedSavedResumeId : uploadedResumeId
    const existingJobId =
      jobMode === 'saved' ? selectedSavedJobId : createdJobId

    setIsSubmitting(true)
    setUploadProgress(existingResumeId ? 100 : 0)
    setActiveStage(existingResumeId ? (existingJobId ? 'analyzing' : 'saving_job') : 'uploading')

    try {
      const analysisResponse = await runAnalysisWorkflow({
        file: resumeMode === 'upload' ? selectedFile : null,
        existingResumeId,
        jobTitle,
        jobDescription,
        existingJobId,
        onStageChange: setActiveStage,
        onUploadProgress: setUploadProgress,
        onResumeCreated: (resume) => {
          setUploadedResumeId(resume.id)
          setSavedResumes((prev) =>
            prev.some((item) => item.id === resume.id) ? prev : [resume, ...prev]
          )
        },
        onJobCreated: (job) => {
          setCreatedJobId(job.id)
          setSavedJobs((prev) =>
            prev.some((item) => item.id === job.id) ? prev : [job, ...prev]
          )
        },
      })

      setUploadedResumeId(null)
      setCreatedJobId(null)
      onAnalysisComplete(analysisResponse)
      navigate(`/results/${analysisResponse.id}`)
    } catch (err) {
      if (err instanceof ApiClientError && err.validationErrors) {
        if (err.validationErrors.jobTitle) {
          setJobTitleError(err.validationErrors.jobTitle)
        }
        if (err.validationErrors.description) {
          setJdError(err.validationErrors.description)
        }
      }
      const message =
        err instanceof Error
          ? err.message
          : 'Unable to complete resume analysis. Please try again.'
      setApiError(message)
    } finally {
      setIsSubmitting(false)
      setActiveStage(null)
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
            Upload your resume and enter the target job description to calculate ATS compatibility.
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
              ? 'Backend Connected'
              : serviceStatus === 'offline'
              ? 'Backend Unreachable'
              : 'Checking Backend...'}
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

      {isSubmitting && <LoadingState stage={activeStage} uploadProgress={uploadProgress} />}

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
              setUploadedResumeId(null)
              if (file) setFileError(null)
              setApiError(null)
            }}
            validationError={fileError}
            onValidationError={setFileError}
            disabled={isSubmitting}
            mode={resumeMode}
            onModeChange={(nextMode) => {
              setResumeMode(nextMode)
              setUploadedResumeId(null)
              setFileError(null)
              setApiError(null)
            }}
            savedResumes={savedResumes}
            selectedSavedResumeId={selectedSavedResumeId}
            onSelectSavedResume={(id) => {
              setSelectedSavedResumeId(id || null)
              setFileError(null)
              setApiError(null)
            }}
            persistedResumeId={resumeMode === 'upload' ? uploadedResumeId : null}
          />

          <JobDescriptionInput
            jobTitle={jobTitle}
            onJobTitleChange={(val) => {
              setJobTitle(val)
              setCreatedJobId(null)
              if (val.trim().length >= MIN_JOB_TITLE_CHARS && val.length <= MAX_JOB_TITLE_CHARS) {
                setJobTitleError(null)
              }
              setApiError(null)
            }}
            jobDescription={jobDescription}
            onJobDescriptionChange={(val) => {
              setJobDescription(val)
              setCreatedJobId(null)
              if (val.trim().length >= MIN_JOB_DESCRIPTION_CHARS) {
                setJdError(null)
              }
              setApiError(null)
            }}
            jobTitleError={jobTitleError}
            validationError={jdError}
            disabled={isSubmitting}
            mode={jobMode}
            onModeChange={(nextMode) => {
              setJobMode(nextMode)
              setCreatedJobId(null)
              setJobTitleError(null)
              setJdError(null)
              setApiError(null)
            }}
            savedJobs={savedJobs}
            selectedSavedJobId={selectedSavedJobId}
            onSelectSavedJob={(id) => {
              setSelectedSavedJobId(id || null)
              setJdError(null)
              setApiError(null)
            }}
            persistedJobId={jobMode === 'create' ? createdJobId : null}
          />
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <p className="text-xs text-slate-500">
            Saves your resume and job description to your account and runs ATS &amp; semantic analysis
            through the Spring Boot backend.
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
