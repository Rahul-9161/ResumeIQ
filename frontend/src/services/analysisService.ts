import axios from 'axios'
import {
  apiClient,
  ApiClientError,
  BACKEND_ROOT_URL,
  normalizeSpringApiError,
} from '@/services/api'
import { createJobDescription } from '@/services/jobService'
import { uploadResume } from '@/services/resumeService'
import type {
  AnalysisResponse,
  AnalysisSummaryResponse,
  BackendHealthResponse,
  CreateAnalysisRequest,
  FullAnalysisResponse,
  JobDescriptionResponse,
  PagedResponse,
  ResumeResponse,
} from '@/types/analysis'

export type AnalysisStage = 'uploading' | 'saving_job' | 'analyzing'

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

function isValidAnalysisResponse(data: unknown): data is AnalysisResponse {
  if (typeof data !== 'object' || data === null) return false
  const r = data as Record<string, unknown>
  return (
    typeof r.id === 'string' &&
    typeof r.resumeId === 'string' &&
    typeof r.resumeFileName === 'string' &&
    typeof r.jobDescriptionId === 'string' &&
    typeof r.overallScore === 'number' &&
    typeof r.atsScore === 'number' &&
    typeof r.semanticScore === 'number' &&
    isValidFullAnalysisResponse(r.analysisResult)
  )
}

export async function checkBackendHealth(): Promise<BackendHealthResponse> {
  try {
    const response = await axios.get<BackendHealthResponse>(
      `${BACKEND_ROOT_URL}/actuator/health`,
      { timeout: 5000 }
    )
    return response.data
  } catch (error) {
    throw normalizeSpringApiError(error, 'Unable to reach the ResumeIQ backend service.')
  }
}

export async function createAnalysis(
  request: CreateAnalysisRequest
): Promise<AnalysisResponse> {
  try {
    const response = await apiClient.post<unknown>('/analyses', request)
    if (!isValidAnalysisResponse(response.data)) {
      throw new ApiClientError(
        'Received an unexpected analysis payload from the server.',
        502,
        undefined,
        true
      )
    }
    return response.data
  } catch (error) {
    if (axios.isAxiosError(error) && error.code === 'ECONNABORTED') {
      throw new ApiClientError(
        'The analysis request timed out. The AI service may still be processing — please retry.',
        undefined,
        undefined,
        true
      )
    }
    throw normalizeSpringApiError(
      error,
      'Unable to complete resume analysis. Please try again.'
    )
  }
}

export interface RunAnalysisWorkflowParams {
  file: File | null
  existingResumeId: string | null
  jobTitle: string
  jobDescription: string
  existingJobId: string | null
  onStageChange?: (stage: AnalysisStage) => void
  onUploadProgress?: (percent: number) => void
  onResumeCreated?: (resume: ResumeResponse) => void
  onJobCreated?: (job: JobDescriptionResponse) => void
}

export async function runAnalysisWorkflow({
  file,
  existingResumeId,
  jobTitle,
  jobDescription,
  existingJobId,
  onStageChange,
  onUploadProgress,
  onResumeCreated,
  onJobCreated,
}: RunAnalysisWorkflowParams): Promise<AnalysisResponse> {
  let resumeId = existingResumeId

  if (!resumeId) {
    if (!file) {
      throw new ApiClientError(
        'Please upload or select a PDF or DOCX resume.',
        400,
        undefined,
        false
      )
    }
    onStageChange?.('uploading')
    const uploaded = await uploadResume(file, onUploadProgress)
    resumeId = uploaded.id
    onResumeCreated?.(uploaded)
  } else {
    onUploadProgress?.(100)
  }

  let jobDescriptionId = existingJobId
  if (!jobDescriptionId) {
    onStageChange?.('saving_job')
    const savedJob = await createJobDescription({
      jobTitle,
      description: jobDescription,
    })
    jobDescriptionId = savedJob.id
    onJobCreated?.(savedJob)
  }

  onStageChange?.('analyzing')
  return createAnalysis({ resumeId, jobDescriptionId })
}

function isAnalysisSummary(item: unknown): item is AnalysisSummaryResponse {
  if (typeof item !== 'object' || item === null) return false
  const r = item as Partial<AnalysisSummaryResponse>
  return (
    typeof r.id === 'string' &&
    typeof r.resumeId === 'string' &&
    typeof r.resumeFileName === 'string' &&
    typeof r.jobDescriptionId === 'string' &&
    typeof r.overallScore === 'number' &&
    typeof r.atsScore === 'number' &&
    typeof r.semanticScore === 'number' &&
    typeof r.createdAt === 'string'
  )
}

function isPagedAnalysisResponse(
  data: unknown
): data is PagedResponse<AnalysisSummaryResponse> {
  if (typeof data !== 'object' || data === null) return false
  const r = data as Partial<PagedResponse<unknown>>
  return (
    Array.isArray(r.content) &&
    r.content.every(isAnalysisSummary) &&
    typeof r.page === 'number' &&
    typeof r.size === 'number' &&
    typeof r.totalElements === 'number' &&
    typeof r.totalPages === 'number' &&
    typeof r.last === 'boolean'
  )
}

export async function listAnalyses(
  page = 0,
  size = 20
): Promise<PagedResponse<AnalysisSummaryResponse>> {
  try {
    const response = await apiClient.get<unknown>('/analyses', {
      params: { page, size },
    })
    if (!isPagedAnalysisResponse(response.data)) {
      throw new ApiClientError(
        'Received an unexpected analysis history response format.',
        502,
        undefined,
        true
      )
    }
    return response.data
  } catch (error) {
    throw normalizeSpringApiError(error, 'Unable to load analysis history.')
  }
}

export async function getAnalysisById(id: string): Promise<AnalysisResponse> {
  try {
    const response = await apiClient.get<unknown>(
      `/analyses/${encodeURIComponent(id)}`
    )
    if (!isValidAnalysisResponse(response.data)) {
      throw new ApiClientError(
        'Received an unexpected analysis payload from the server.',
        502,
        undefined,
        true
      )
    }
    return response.data
  } catch (error) {
    throw normalizeSpringApiError(
      error,
      'Unable to load the requested analysis report.'
    )
  }
}

export async function deleteAnalysis(id: string): Promise<void> {
  try {
    await apiClient.delete(`/analyses/${encodeURIComponent(id)}`)
  } catch (error) {
    throw normalizeSpringApiError(error, 'Unable to delete analysis report.')
  }
}
