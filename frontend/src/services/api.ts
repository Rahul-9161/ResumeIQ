import axios from 'axios'
import type { SpringApiError, UserSummary } from '@/types/auth'

const TOKEN_STORAGE_KEY = 'resumeiq_access_token'
const USER_STORAGE_KEY = 'resumeiq_user'

/**
 * Centralized API client for the ResumeIQ Spring Boot backend.
 * Authentication uses a short-lived sessionStorage JWT bearer token;
 * service-to-service AI credentials remain strictly on the backend.
 */
export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim() || '/api/v1'

export const BACKEND_ROOT_URL: string = (() => {
  if (/^https?:\/\//i.test(API_BASE_URL)) {
    try {
      return new URL(API_BASE_URL).origin
    } catch {
      return ''
    }
  }
  return ''
})()

export class ApiClientError extends Error {
  readonly status?: number
  readonly validationErrors?: Record<string, string>
  readonly retryable: boolean

  constructor(
    message: string,
    status?: number,
    validationErrors?: Record<string, string>,
    retryable = false
  ) {
    super(message)
    this.name = 'ApiClientError'
    this.status = status
    this.validationErrors = validationErrors
    this.retryable = retryable
  }
}

export function getStoredAccessToken(): string | null {
  try {
    const token = sessionStorage.getItem(TOKEN_STORAGE_KEY)
    return token && token.trim().length > 0 ? token.trim() : null
  } catch {
    return null
  }
}

export function getStoredUser(): UserSummary | null {
  try {
    const raw = sessionStorage.getItem(USER_STORAGE_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw) as Partial<UserSummary>
    if (
      typeof parsed?.id === 'string' &&
      typeof parsed?.email === 'string' &&
      typeof parsed?.name === 'string'
    ) {
      return {
        id: parsed.id,
        name: parsed.name,
        email: parsed.email,
        role: typeof parsed.role === 'string' ? parsed.role : 'USER',
        createdAt: typeof parsed.createdAt === 'string' ? parsed.createdAt : '',
      }
    }
    return null
  } catch {
    return null
  }
}

export function storeAuthSession(accessToken: string, user: UserSummary): void {
  try {
    sessionStorage.setItem(TOKEN_STORAGE_KEY, accessToken)
    sessionStorage.setItem(USER_STORAGE_KEY, JSON.stringify(user))
  } catch {
    // Ignore storage quota issues cleanly
  }
}

export function clearAuthSession(): void {
  try {
    sessionStorage.removeItem(TOKEN_STORAGE_KEY)
    sessionStorage.removeItem(USER_STORAGE_KEY)
  } catch {
    // Ignore storage access errors cleanly
  }
}

type UnauthorizedListener = () => void
let unauthorizedListener: UnauthorizedListener | null = null

export function setUnauthorizedListener(listener: UnauthorizedListener | null): void {
  unauthorizedListener = listener
}

function isAuthEndpointUrl(url: string | undefined): boolean {
  if (!url) return false
  return url.includes('/auth/login') || url.includes('/auth/register')
}

export function normalizeSpringApiError(
  error: unknown,
  fallbackMessage = 'An unexpected error occurred. Please try again.'
): ApiClientError {
  if (error instanceof ApiClientError) {
    return error
  }

  if (!axios.isAxiosError(error)) {
    return new ApiClientError(fallbackMessage, undefined, undefined, true)
  }

  if (error.code === 'ECONNABORTED') {
    return new ApiClientError(
      'The request timed out. Please try again.',
      undefined,
      undefined,
      true
    )
  }

  if (!error.response) {
    return new ApiClientError(
      'Unable to reach the ResumeIQ backend server. Confirm Spring Boot is running and try again.',
      undefined,
      undefined,
      true
    )
  }

  const { status, data } = error.response
  const payload =
    typeof data === 'object' && data !== null ? (data as SpringApiError) : undefined

  const rawMessage =
    typeof payload?.message === 'string' && payload.message.trim().length > 0
      ? payload.message.trim()
      : undefined

  const safeMessage =
    rawMessage && !rawMessage.includes('Traceback') ? rawMessage : undefined

  const validationErrors =
    payload?.validationErrors &&
    typeof payload.validationErrors === 'object' &&
    !Array.isArray(payload.validationErrors)
      ? payload.validationErrors
      : undefined

  if (validationErrors && Object.keys(validationErrors).length > 0) {
    const firstFieldError = Object.values(validationErrors)[0]
    return new ApiClientError(
      firstFieldError || safeMessage || 'Please check the highlighted form fields.',
      status,
      validationErrors,
      false
    )
  }

  if (status === 401) {
    return new ApiClientError(
      safeMessage || 'Authentication is required. Please sign in and try again.',
      401,
      undefined,
      false
    )
  }

  if (status >= 500) {
    return new ApiClientError(
      'The server encountered an unexpected error. Please try again shortly.',
      status,
      undefined,
      true
    )
  }

  return new ApiClientError(
    safeMessage || fallbackMessage,
    status,
    undefined,
    false
  )
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60_000,
})

apiClient.interceptors.request.use((config) => {
  const token = getStoredAccessToken()
  if (token) {
    config.headers.set('Authorization', `Bearer ${token}`)
  } else if (config.headers.has('Authorization')) {
    config.headers.delete('Authorization')
  }
  return config
})

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (
      axios.isAxiosError(error) &&
      error.response?.status === 401 &&
      !isAuthEndpointUrl(error.config?.url)
    ) {
      const hadToken = Boolean(getStoredAccessToken())
      clearAuthSession()
      if (hadToken || unauthorizedListener) {
        unauthorizedListener?.()
      }
    }
    return Promise.reject(error)
  }
)
