import axios from 'axios'
import { apiClient, normalizeSpringApiError } from '@/services/api'
import type { ResumeResponse } from '@/types/analysis'

export const MAX_FILE_SIZE_MB = 10
export const MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
export const ALLOWED_EXTENSIONS = ['.pdf', '.docx'] as const

function normalizeResumeUploadError(error: unknown): never {
  if (axios.isAxiosError(error) && error.response) {
    const { status } = error.response
    if (status === 413) {
      throw normalizeSpringApiError(
        error,
        `File size exceeds the ${MAX_FILE_SIZE_MB} MB limit.`
      )
    }
    if (status === 415) {
      throw normalizeSpringApiError(
        error,
        'Unsupported file format. Please upload a valid PDF or DOCX resume.'
      )
    }
    if (status === 400) {
      throw normalizeSpringApiError(
        error,
        'The uploaded file is invalid or empty. Please select another PDF or DOCX file.'
      )
    }
  }
  throw normalizeSpringApiError(error, 'Failed to upload resume. Please try again.')
}

function isResumeResponse(data: unknown): data is ResumeResponse {
  if (typeof data !== 'object' || data === null) return false
  const r = data as Partial<ResumeResponse>
  return (
    typeof r.id === 'string' &&
    typeof r.originalFileName === 'string' &&
    typeof r.fileType === 'string' &&
    typeof r.fileSize === 'number' &&
    typeof r.uploadedAt === 'string'
  )
}

export async function uploadResume(
  file: File,
  onUploadProgress?: (percent: number) => void
): Promise<ResumeResponse> {
  const formData = new FormData()
  formData.append('file', file)

  try {
    const response = await apiClient.post<unknown>('/resumes', formData, {
      onUploadProgress: (event) => {
        if (!onUploadProgress || !event.total) return
        const pct = Math.min(100, Math.round((event.loaded / event.total) * 100))
        onUploadProgress(pct)
      },
    })
    if (!isResumeResponse(response.data)) {
      throw normalizeSpringApiError(
        new Error('Unexpected response format from resume upload.')
      )
    }
    return response.data
  } catch (error) {
    normalizeResumeUploadError(error)
  }
}

export async function listResumes(): Promise<ResumeResponse[]> {
  try {
    const response = await apiClient.get<ResumeResponse[]>('/resumes')
    return Array.isArray(response.data) ? response.data : []
  } catch (error) {
    throw normalizeSpringApiError(error, 'Unable to load your saved resumes.')
  }
}

export async function getResumeById(id: string): Promise<ResumeResponse> {
  try {
    const response = await apiClient.get<ResumeResponse>(`/resumes/${encodeURIComponent(id)}`)
    return response.data
  } catch (error) {
    throw normalizeSpringApiError(error, 'Unable to load resume metadata.')
  }
}

export async function deleteResume(id: string): Promise<void> {
  try {
    await apiClient.delete(`/resumes/${encodeURIComponent(id)}`)
  } catch (error) {
    throw normalizeSpringApiError(error, 'Unable to delete resume.')
  }
}
