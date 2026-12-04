import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { useMutation } from '@tanstack/react-query'
import { authRequest, type AuthSession } from './api'

const SESSION_KEY = 'matchpoint.auth.session'
type AuthContextValue = {
  session: AuthSession | null
  signIn: (email: string, password: string, remember: boolean) => Promise<AuthSession>
  register: (email: string, password: string, fullName: string) => Promise<AuthSession>
  signOut: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

function readSession() {
  try {
    return JSON.parse(localStorage.getItem(SESSION_KEY) ?? sessionStorage.getItem(SESSION_KEY) ?? 'null') as AuthSession | null
  } catch {
    return null
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<AuthSession | null>(readSession)
  const persist = useCallback((value: AuthSession | null, remember = true) => {
    setSession(value)
    if (!value) {
      localStorage.removeItem(SESSION_KEY)
      sessionStorage.removeItem(SESSION_KEY)
      return
    }
    const serialized = JSON.stringify(value)
    if (remember) {
      localStorage.setItem(SESSION_KEY, serialized)
      sessionStorage.removeItem(SESSION_KEY)
    } else {
      sessionStorage.setItem(SESSION_KEY, serialized)
      localStorage.removeItem(SESSION_KEY)
    }
  }, [])

  useEffect(() => {
    const handleSessionUpdate = (event: Event) => {
      const updated = (event as CustomEvent<AuthSession>).detail
      if (updated) setSession(updated)
    }
    const handleSessionExpired = () => persist(null)
    window.addEventListener('matchpoint:session-updated', handleSessionUpdate)
    window.addEventListener('matchpoint:session-expired', handleSessionExpired)
    return () => {
      window.removeEventListener('matchpoint:session-updated', handleSessionUpdate)
      window.removeEventListener('matchpoint:session-expired', handleSessionExpired)
    }
  }, [persist])

  const signInMutation = useMutation({
    mutationFn: ({ email, password }: { email: string; password: string }) => authRequest<AuthSession>('login', { email, password }),
  })
  const registerMutation = useMutation({
    mutationFn: ({ email, password, fullName }: { email: string; password: string; fullName: string }) => authRequest<AuthSession>('register', { email, password, full_name: fullName }),
  })
  const signIn = useCallback(async (email: string, password: string, remember: boolean) => {
    const result = await signInMutation.mutateAsync({ email, password })
    persist(result, remember)
    return result
  }, [persist, signInMutation])
  const register = useCallback(async (email: string, password: string, fullName: string) => {
    const result = await registerMutation.mutateAsync({ email, password, fullName })
    persist(result)
    return result
  }, [persist, registerMutation])
  const signOut = useCallback(async () => {
    if (session) {
      try { await authRequest('logout', { refresh_token: session.refresh_token }, session.access_token) } catch { /* Clear the client session even when the API is unreachable. */ }
    }
    persist(null)
  }, [persist, session])

  const value = useMemo(() => ({ session, signIn, register, signOut }), [session, signIn, register, signOut])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
