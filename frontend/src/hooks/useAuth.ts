import { createContext, useContext } from 'react'
import type { LoginRequest, RegisterRequest, UserSummary } from '@/types/auth'

export interface AuthContextValue {
  user: UserSummary | null
  accessToken: string | null
  isAuthenticated: boolean
  login: (payload: LoginRequest) => Promise<void>
  register: (payload: RegisterRequest) => Promise<void>
  logout: () => void
}

export const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return ctx
}
