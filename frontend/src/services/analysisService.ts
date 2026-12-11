import axios from 'axios'
import { apiClient } from '@/services/api'
import type { FullAnalysisResponse, HealthResponse } from '@/types/analysis'

export const MAX_FILE_SIZE_MB = 10
export const MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
export const MIN_JOB_DESCRIPTION_CHARS = 50
export const ALLOWED_EXTENSIONS = ['.pdf', '.docx'] as const

export class AnalysisApiError extends Error {
  readonly status?: number
  readonly retryable: boolean

  constructor(message: string, status?: number, retryable = true) {
    super(message)
    this.name = 'AnalysisApiError'
    this.status = status
    this.retryable = retryable
  }
}

function extractBackendDetail(data: unknown): string | null {
  if (typeof data !== 'object' || data === null) {
    return null
  }
  const record = data as Record<string, unknown>
  if (typeof record.detail === 'string' && record.detail.trim().length > 0) {
    // Guard against leaking stack traces even if a server misbehaves
    if (record.detail.includes('Traceback')) {
      return null
    }
    return record.detail.trim()
  }
  return null
}

function isValidFullAnalysisResponse(data: unknown): data is FullAnalysisResponse {
  if (typeof data !== 'object' || data === null) return false
  const r = data as Record<string, unknown>
  return (
    typeof r.overall_score === 'number' &&
    typeof r.semantic_score === 'number' &&
    typeof r.ats_score === 'object' &&
    r.ats_score !== null &&
    typeof r.skill_gap === 'object' &&
    r.skill_gap !== null &&
    typeof r.preferred_skills === 'object' &&
    r.preferred_skills !== null &&
    typeof r.resume === 'object' &&
    r.resume !== null &&
    typeof r.job === 'object' &&
    r.job !== null &&
    Array.isArray(r.recommendations)
  )
}

function normalizeApiError(error: unknown): AnalysisApiError {
  if (error instanceof AnalysisApiError) {
    return error
  }

  if (!axios.isAxiosError(error)) {
    return new AnalysisApiError(
      'An unexpected error occurred while analyzing your resume. Please try again.',
      undefined,
      true
    )
  }

  if (error.code === 'ECONNABORTED') {
    return new AnalysisApiError(
      'The analysis request timed out. The AI model may be warming up — please try again.',
      undefined,
      true
    )
  }

  if (!error.response) {
    return new AnalysisApiError(
      'Unable to reach the ResumeIQ AI service. Confirm the FastAPI server is running on port 8000 and try again.',
      undefined,
      true
    )
  }

  const { status, data } = error.response
  const serverDetail = extractBackendDetail(data)

  switch (status) {
    case 400:
      return new AnalysisApiError(
        serverDetail || 'The uploaded file is invalid or empty. Please select another PDF or DOCX file.',
        400,
        false
      )
    case 401:
      return new AnalysisApiError(
        'API authentication failed. Check VITE_AI_SERVICE_API_KEY in frontend/.env.local and ensure it matches AI_SERVICE_API_KEY.',
        401,
        false
      )
    case 413:
      return new AnalysisApiError(
        serverDetail || `File size exceeds the ${MAX_FILE_SIZE_MB} MB limit. Please upload a smaller file.`,
        413,
        false
      )
    case 415:
      return new AnalysisApiError(
        serverDetail || 'Unsupported file format. Please upload a valid PDF or DOCX resume.',
        415,
        false
      )
    case 422:
      return new AnalysisApiError(
        serverDetail ||
          'We could not process the uploaded document or job description. Verify the PDF/DOCX contains selectable text and the job description is at least 50 characters.',
        422,
        false
      )
    case 500:
    case 502:
    case 503:
      return new AnalysisApiError(
        'The AI analysis service encountered a temporary server error. Please try again in a moment.',
        status,
        true
      )
    default:
      return new AnalysisApiError(
        serverDetail || `Request failed with status ${status}. Please try again.`,
        status,
        status >= 500
      )
  }
}

export async function checkHealth(): Promise<HealthResponse> {
  try {
    const response = await apiClient.get<HealthResponse>('/health', { timeout: 5000 })
    return response.data
  } catch (error) {
    throw normalizeApiError(error)
  }
}

export interface AnalyzeFullParams {
  file: File
  jobDescription: string
  jobTitle?: string
  onUploadProgress?: (percent: number) => void
}

export async function analyzeResumeFull({
  file,
  jobDescription,
  jobTitle,
  onUploadProgress,
}: AnalyzeFullParams): Promise<FullAnalysisResponse> {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('job_description', jobDescription.trim())
  if (jobTitle && jobTitle.trim()) {
    formData.append('job_title', jobTitle.trim())
  }

  try {
    const response = await apiClient.post<unknown>('/api/v1/analyze/full', formData, {
      onUploadProgress: (event) => {
        if (!onUploadProgress || !event.total) return
        const pct = Math.min(100, Math.round((event.loaded / event.total) * 100))
        onUploadProgress(pct)
      },
    })

    if (!isValidFullAnalysisResponse(response.data)) {
      throw new AnalysisApiError(
        'Received an unexpected response format from the analysis service.',
        502,
        true
      )
    }

    return response.data
  } catch (error) {
    throw normalizeApiError(error)
  }
}
