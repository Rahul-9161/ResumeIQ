import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { AuthContext } from '@/hooks/useAuth'
import {
  clearAuthSession,
  getStoredAccessToken,
  getStoredUser,
  setUnauthorizedListener,
} from '@/services/api'
import { loginUser, logoutUser, registerUser } from '@/services/authService'
import type { LoginRequest, RegisterRequest, UserSummary } from '@/types/auth'

interface AuthState {
  accessToken: string | null
  user: UserSummary | null
}

function loadInitialAuthState(): AuthState {
  const token = getStoredAccessToken()
  const user = getStoredUser()
  if (!token || !user) {
    clearAuthSession()
    return { accessToken: null, user: null }
  }
  return { accessToken: token, user }
}

interface AuthProviderProps {
  children: ReactNode
  onSessionCleared?: () => void
}

export function AuthProvider({ children, onSessionCleared }: AuthProviderProps) {
  const [auth, setAuth] = useState<AuthState>(loadInitialAuthState)

  const handleLogout = useCallback(() => {
    logoutUser()
    setAuth((prev) =>
      prev.accessToken === null && prev.user === null ? prev : { accessToken: null, user: null }
    )
    onSessionCleared?.()
  }, [onSessionCleared])

  useEffect(() => {
    setUnauthorizedListener(() => {
      handleLogout()
    })
    return () => {
      setUnauthorizedListener(null)
    }
  }, [handleLogout])

  const login = useCallback(async (payload: LoginRequest) => {
    const response = await loginUser(payload)
    setAuth({ accessToken: response.accessToken, user: response.user })
  }, [])

  const register = useCallback(async (payload: RegisterRequest) => {
    const response = await registerUser(payload)
    setAuth({ accessToken: response.accessToken, user: response.user })
  }, [])

  const value = useMemo(
    () => ({
      user: auth.user,
      accessToken: auth.accessToken,
      isAuthenticated: Boolean(auth.accessToken && auth.user),
      login,
      register,
      logout: handleLogout,
    }),
    [auth.accessToken, auth.user, handleLogout, login, register]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
