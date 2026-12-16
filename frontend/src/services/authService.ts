import {
  apiClient,
  clearAuthSession,
  normalizeSpringApiError,
  storeAuthSession,
} from '@/services/api'
import type { AuthResponse, LoginRequest, RegisterRequest } from '@/types/auth'

function validateAuthResponse(data: unknown): AuthResponse {
  if (typeof data !== 'object' || data === null) {
    throw new Error('Unexpected authentication response format.')
  }
  const r = data as Partial<AuthResponse>
  if (
    typeof r.accessToken !== 'string' ||
    r.accessToken.trim().length === 0 ||
    !r.user ||
    typeof r.user.id !== 'string' ||
    typeof r.user.email !== 'string' ||
    typeof r.user.name !== 'string'
  ) {
    throw new Error('Incomplete authentication response from server.')
  }
  return r as AuthResponse
}

export async function registerUser(payload: RegisterRequest): Promise<AuthResponse> {
  try {
    const response = await apiClient.post<unknown>('/auth/register', {
      name: payload.name.trim(),
      email: payload.email.trim(),
      password: payload.password,
    })
    const auth = validateAuthResponse(response.data)
    storeAuthSession(auth.accessToken, auth.user)
    return auth
  } catch (error) {
    throw normalizeSpringApiError(
      error,
      'Registration failed. Please check your details and try again.'
    )
  }
}

export async function loginUser(payload: LoginRequest): Promise<AuthResponse> {
  try {
    const response = await apiClient.post<unknown>('/auth/login', {
      email: payload.email.trim(),
      password: payload.password,
    })
    const auth = validateAuthResponse(response.data)
    storeAuthSession(auth.accessToken, auth.user)
    return auth
  } catch (error) {
    throw normalizeSpringApiError(
      error,
      'Unable to sign in. Please verify your email and password.'
    )
  }
}

export function logoutUser(): void {
  clearAuthSession()
}
