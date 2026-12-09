import type { AuthSession } from './api'

export const SESSION_KEY = 'matchpoint.auth.session'

let generation = 0
let identity: AuthSession | null = null
const acceptedTokens = new Set<string>()

export function readSession(): AuthSession | null {
  try {
    const value = JSON.parse(
      localStorage.getItem(SESSION_KEY) ??
      sessionStorage.getItem(SESSION_KEY) ??
      'null'
    )

    if (!value ||
        typeof value.access_token !== 'string' ||
        typeof value.refresh_token !== 'string' ||
        typeof value.user?.id !== 'string' ||
        !value.access_token ||
        !value.refresh_token ||
        !value.user.id) return null

    return value as AuthSession
  } catch {
    return null
  }
}

export function resetSessionBoundary() {
  generation += 1
  acceptedTokens.clear()
  identity = readSession()

  if (identity) {
    acceptedTokens.add(identity.access_token)
  }
}

export function currentSession() {
  const session = readSession()

  if (session?.user.id !== identity?.user.id ||
      session?.refresh_token !== identity?.refresh_token) {
    resetSessionBoundary()
  }

  return { session: identity, generation }
}

export function captureSession(token: string) {
  const current = currentSession()

  if (!current.session || !acceptedTokens.has(token)) {
    throw new Error('Session changed. Please try again.')
  }

  return {
    session: current.session,
    generation: current.generation
  }
}

export function isCurrent(expected: number) {
  const current = currentSession()
  return current.generation === expected && current.session !== null
}

export function rotateSession(
  expected: number,
  previous: AuthSession,
  next: AuthSession
): boolean {
  const current = currentSession()

  if (current.generation !== expected ||
      current.session?.refresh_token !== previous.refresh_token ||
      next.user?.id !== previous.user.id ||
      !next.access_token || !next.refresh_token) return false

  const remember = localStorage.getItem(SESSION_KEY) !== null
  const target = remember ? localStorage : sessionStorage
  const other = remember ? sessionStorage : localStorage

  target.setItem(SESSION_KEY, JSON.stringify(next))
  other.removeItem(SESSION_KEY)

  identity = next
  acceptedTokens.add(next.access_token)

  while (acceptedTokens.size > 8) {
    const oldest = acceptedTokens.values().next().value
    if (oldest === undefined) break
    acceptedTokens.delete(oldest)
  }

  window.dispatchEvent(new CustomEvent(
    'matchpoint:session-updated',
    { detail: next }
  ))

  return true
}

export function expireSession(expected: number) {
  if (!isCurrent(expected)) return

  localStorage.removeItem(SESSION_KEY)
  sessionStorage.removeItem(SESSION_KEY)

  resetSessionBoundary()
  window.dispatchEvent(new Event('matchpoint:session-expired'))
}