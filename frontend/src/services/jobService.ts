import { apiClient, normalizeSpringApiError } from '@/services/api'
import type { JobDescriptionRequest, JobDescriptionResponse } from '@/types/analysis'

export const MIN_JOB_TITLE_CHARS = 2
export const MAX_JOB_TITLE_CHARS = 255
export const MIN_JOB_DESCRIPTION_CHARS = 50
export const MAX_JOB_DESCRIPTION_CHARS = 50_000

function isJobDescriptionResponse(data: unknown): data is JobDescriptionResponse {
  if (typeof data !== 'object' || data === null) return false
  const r = data as Partial<JobDescriptionResponse>
  return (
    typeof r.id === 'string' &&
    typeof r.jobTitle === 'string' &&
    typeof r.description === 'string' &&
    typeof r.createdAt === 'string'
  )
}

export async function createJobDescription(
  payload: JobDescriptionRequest
): Promise<JobDescriptionResponse> {
  try {
    const response = await apiClient.post<unknown>('/jobs', {
      jobTitle: payload.jobTitle.trim(),
      description: payload.description.trim(),
    })
    if (!isJobDescriptionResponse(response.data)) {
      throw normalizeSpringApiError(
        new Error('Unexpected response format when saving job description.')
      )
    }
    return response.data
  } catch (error) {
    throw normalizeSpringApiError(error, 'Unable to save job description. Please check your input.')
  }
}

export async function listJobDescriptions(): Promise<JobDescriptionResponse[]> {
  try {
    const response = await apiClient.get<JobDescriptionResponse[]>('/jobs')
    return Array.isArray(response.data) ? response.data : []
  } catch (error) {
    throw normalizeSpringApiError(error, 'Unable to load saved job descriptions.')
  }
}

export async function getJobDescriptionById(id: string): Promise<JobDescriptionResponse> {
  try {
    const response = await apiClient.get<JobDescriptionResponse>(
      `/jobs/${encodeURIComponent(id)}`
    )
    return response.data
  } catch (error) {
    throw normalizeSpringApiError(error, 'Unable to load job description.')
  }
}

export async function updateJobDescription(
  id: string,
  payload: JobDescriptionRequest
): Promise<JobDescriptionResponse> {
  try {
    const response = await apiClient.put<JobDescriptionResponse>(
      `/jobs/${encodeURIComponent(id)}`,
      {
        jobTitle: payload.jobTitle.trim(),
        description: payload.description.trim(),
      }
    )
    return response.data
  } catch (error) {
    throw normalizeSpringApiError(error, 'Unable to update job description.')
  }
}

export async function deleteJobDescription(id: string): Promise<void> {
  try {
    await apiClient.delete(`/jobs/${encodeURIComponent(id)}`)
  } catch (error) {
    throw normalizeSpringApiError(error, 'Unable to delete job description.')
  }
}
