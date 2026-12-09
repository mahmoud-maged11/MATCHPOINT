import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { AuthSession } from '../src/api'
import {
  SESSION_KEY,
  readSession,
  resetSessionBoundary,
  captureSession,
  isCurrent,
  rotateSession,
  expireSession
} from '../src/session'

function storage() {
  const values = new Map<string, string>()

  return {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
    removeItem: (key: string) => values.delete(key),
    clear: () => values.clear()
  }
}

function session(user: string, version = 1): AuthSession {
  return {
    access_token: `synthetic-access-${user}-${version}`,
    refresh_token: `synthetic-refresh-${user}-${version}`,
    expires_at: '2099-01-01T00:00:00Z',
    user: {
      id: user,
      email: `${user}@example.test`,
      full_name: user,
      created_at: '2026-01-01T00:00:00Z',
      last_login_at: null
    }
  }
}

function login(value: AuthSession, remember = true) {
  localStorage.removeItem(SESSION_KEY)
  sessionStorage.removeItem(SESSION_KEY)

  const target = remember ? localStorage : sessionStorage
  target.setItem(SESSION_KEY, JSON.stringify(value))

  resetSessionBoundary()
}

beforeEach(() => {
  vi.stubGlobal('localStorage', storage())
  vi.stubGlobal('sessionStorage', storage())
  vi.stubGlobal('window', { dispatchEvent: vi.fn() })
  resetSessionBoundary()
})

describe('Session boundary regression', () => {
  it('rejects malformed storage', () => {
    localStorage.setItem(SESSION_KEY, '{invalid')
    expect(readSession()).toBeNull()
  })

  it('rejects incomplete sessions', () => {
    localStorage.setItem(SESSION_KEY, JSON.stringify({ user: {} }))
    expect(readSession()).toBeNull()
  })

  it('restores remembered sessions', () => {
    login(session('a'))
    expect(readSession()?.user.id).toBe('a')
  })

  it('restores non-remembered sessions', () => {
    login(session('a'), false)
    expect(localStorage.getItem(SESSION_KEY)).toBeNull()
    expect(readSession()?.user.id).toBe('a')
  })

  it('rejects tokens from another account', () => {
    login(session('a'))
    expect(() => captureSession(session('b').access_token)).toThrow()
  })

  it('preserves same-session requests after rotation', () => {
    const first = session('a')
    const next = session('a', 2)
    login(first)

    const captured = captureSession(first.access_token)

    expect(rotateSession(captured.generation, first, next)).toBe(true)
    expect(captureSession(first.access_token).session.access_token)
      .toBe(next.access_token)
    expect(isCurrent(captured.generation)).toBe(true)
  })

  it('rejects late refresh after account switch', () => {
    const first = session('a')
    login(first)

    const captured = captureSession(first.access_token)
    login(session('b'))

    expect(rotateSession(captured.generation, first, session('a', 2)))
      .toBe(false)
    expect(readSession()?.user.id).toBe('b')
  })

  it('rejects late refresh after logout', () => {
    const first = session('a')
    login(first)

    const captured = captureSession(first.access_token)
    expireSession(captured.generation)

    expect(rotateSession(captured.generation, first, session('a', 2)))
      .toBe(false)
    expect(readSession()).toBeNull()
  })

  it('prevents stale expiry from clearing another account', () => {
    const first = session('a')
    login(first)

    const captured = captureSession(first.access_token)
    login(session('b'))
    expireSession(captured.generation)

    expect(readSession()?.user.id).toBe('b')
  })

  it('rejects stale requests after same-account re-login', () => {
    const first = session('a')
    login(first)

    const captured = captureSession(first.access_token)
    login(session('a', 2))

    expect(isCurrent(captured.generation)).toBe(false)
    expect(() => captureSession(first.access_token)).toThrow()
  })

  it('rejects refresh responses for a different user', () => {
    const first = session('a')
    login(first)

    const captured = captureSession(first.access_token)

    expect(rotateSession(captured.generation, first, session('b')))
      .toBe(false)
  })

  it('preserves session-only persistence during rotation', () => {
    const first = session('a')
    login(first, false)

    const captured = captureSession(first.access_token)

    expect(rotateSession(captured.generation, first, session('a', 2)))
      .toBe(true)
    expect(localStorage.getItem(SESSION_KEY)).toBeNull()
    expect(sessionStorage.getItem(SESSION_KEY)).not.toBeNull()
  })
})