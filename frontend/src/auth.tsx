import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { authRequest, type AuthSession } from './api'

import { SESSION_KEY, readSession, resetSessionBoundary } from './session'
type AuthContextValue = {
  session: AuthSession | null
  signIn: (email: string, password: string, remember: boolean) => Promise<AuthSession>
  register: (email: string, password: string, fullName: string) => Promise<AuthSession>
  signOut: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

function createSessionClient() {
  return new QueryClient({
    defaultOptions: {
      mutations: { retry: false },
      queries: { retry: 1, refetchOnWindowFocus: false }
    }
  })
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [queryClient, setQueryClient] = useState(() => createSessionClient())
  const [sessionEpoch, setSessionEpoch] = useState(0)
  const [session, setSession] = useState<AuthSession | null>(readSession)

  const persist = useCallback((value: AuthSession | null, remember = true) => {
    void queryClient.cancelQueries()
    queryClient.clear()
    setQueryClient(createSessionClient())
    setSessionEpoch(epoch => epoch + 1)

    localStorage.removeItem(SESSION_KEY)
    sessionStorage.removeItem(SESSION_KEY)

    if (value) {
      const storage = remember ? localStorage : sessionStorage
      storage.setItem(SESSION_KEY, JSON.stringify(value))
    }

    resetSessionBoundary()
    setSession(value)
  }, [queryClient])

  useEffect(() => {
    const handleSessionUpdate = () => setSession(readSession())
    const handleSessionExpired = () => persist(null)

    const handleStorage = (event: StorageEvent) => {
      if (event.key !== SESSION_KEY && event.key !== null) return
      void queryClient.cancelQueries()
      queryClient.clear()
      setQueryClient(createSessionClient())
      setSessionEpoch(epoch => epoch + 1)
      resetSessionBoundary()
      setSession(readSession())
    }

    window.addEventListener('matchpoint:session-updated', handleSessionUpdate)
    window.addEventListener('matchpoint:session-expired', handleSessionExpired)
    window.addEventListener('storage', handleStorage)

    return () => {
      window.removeEventListener('matchpoint:session-updated', handleSessionUpdate)
      window.removeEventListener('matchpoint:session-expired', handleSessionExpired)
      window.removeEventListener('storage', handleStorage)
    }
  }, [persist, queryClient])

  const signIn = useCallback(async (email: string, password: string, remember: boolean) => {
    const result = await authRequest<AuthSession>('login', { email, password })
    persist(result, remember)
    return result
  }, [persist])

  const register = useCallback(async (email: string, password: string, fullName: string) => {
    const result = await authRequest<AuthSession>('register', {
      email, password, full_name: fullName
    })
    persist(result)
    return result
  }, [persist])

  const signOut = useCallback(async () => {
    const current = readSession()
    persist(null)

    if (current) {
      try {
        await authRequest('logout', {
          refresh_token: current.refresh_token
        }, current.access_token)
      } catch {
        // Local logout remains effective when the API is unavailable.
      }
    }
  }, [persist])

  const value = useMemo(() => ({ session, signIn, register, signOut }), [session, signIn, register, signOut])
  return (
    <AuthContext.Provider value={value}>
      <QueryClientProvider client={queryClient} key={sessionEpoch}>
        {children}
      </QueryClientProvider>
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
