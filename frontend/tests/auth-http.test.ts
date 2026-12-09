import { beforeEach, afterEach, describe, expect, it, vi } from 'vitest'
import { apiGet, type AuthSession } from '../src/api'
import {
  SESSION_KEY,
  readSession,
  resetSessionBoundary
} from '../src/session'

function storage() {
  const values = new Map<string, string>()
  return {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
    removeItem: (key: string) => values.delete(key)
  }
}

function session(user: string, version = 1): AuthSession {
  return {
    access_token: `test-access-${user}-${version}`,
    refresh_token: `test-refresh-${user}-${version}`,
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

function login(value: AuthSession) {
  localStorage.setItem(SESSION_KEY, JSON.stringify(value))
  resetSessionBoundary()
}

function response(data: unknown, status = 200) {
  return new Response(JSON.stringify({
    success: status < 400,
    data: status < 400 ? data : null,
    error: status >= 400
      ? { code: 'TEST_ERROR', message: 'Test failure' }
      : null
  }), {
    status,
    headers: { 'Content-Type': 'application/json' }
  })
}

function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>(done => { resolve = done })
  return { promise, resolve }
}

beforeEach(() => {
  vi.stubGlobal('localStorage', storage())
  vi.stubGlobal('sessionStorage', storage())
  vi.stubGlobal('window', { dispatchEvent: vi.fn() })
  resetSessionBoundary()
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('Authenticated HTTP integration', () => {
  it('deduplicates concurrent refresh requests', async () => {
    const first = session('a')
    const next = session('a', 2)
    login(first)

    let refreshCalls = 0

    vi.stubGlobal('fetch', vi.fn(async (url, init) => {
      if (String(url).endsWith('/auth/refresh')) {
        refreshCalls++
        return response(next)
      }

      const token = new Headers(init?.headers).get('Authorization')

      return token === `Bearer ${next.access_token}`
        ? response({ accepted: true })
        : response(null, 401)
    }))

    const results = await Promise.all(
      Array.from({ length: 10 }, () =>
        apiGet<{ accepted: boolean }>('test', first.access_token)
      )
    )

    expect(results.every(value => value.accepted)).toBe(true)
    expect(refreshCalls).toBe(1)
  })

  it('handles a delayed 401 after another request refreshed', async () => {
    const first = session('a')
    const next = session('a', 2)
    const delayed = deferred<Response>()
    login(first)

    let refreshCalls = 0

    vi.stubGlobal('fetch', vi.fn(async (url, init) => {
      if (String(url).endsWith('/auth/refresh')) {
        refreshCalls++
        return response(next)
      }

      const token = new Headers(init?.headers).get('Authorization')

      if (token === `Bearer ${next.access_token}`) {
        return response({ accepted: true })
      }

      return String(url).endsWith('/slow')
        ? delayed.promise
        : response(null, 401)
    }))

    const slow = apiGet('slow', first.access_token)
    await apiGet('fast', first.access_token)

    delayed.resolve(response(null, 401))

    await expect(slow).resolves.toEqual({ accepted: true })
    expect(refreshCalls).toBe(1)
  })

  it('does not restore a session after logout during refresh', async () => {
    const first = session('a')
    const pending = deferred<Response>()
    const started = deferred<boolean>()
    login(first)

    vi.stubGlobal('fetch', vi.fn(async url => {
      if (String(url).endsWith('/auth/refresh')) {
        started.resolve(true)
        return pending.promise
      }
      return response(null, 401)
    }))

    const request = apiGet('test', first.access_token)
    const rejected = expect(request).rejects.toThrow()

    await started.promise

    localStorage.removeItem(SESSION_KEY)
    resetSessionBoundary()

    pending.resolve(response(session('a', 2)))

    await rejected
    expect(readSession()).toBeNull()
  })

  it('rejects old-account responses after account switching', async () => {
    const first = session('a')
    const pending = deferred<Response>()
    login(first)

    vi.stubGlobal('fetch', vi.fn(() => pending.promise))

    const request = apiGet('test', first.access_token)
    const rejected = expect(request).rejects.toThrow()

    login(session('b'))
    pending.resolve(response({ privateData: 'account-a' }))

    await rejected
    expect(readSession()?.user.id).toBe('b')
  })

  it('rejects stale account tokens before network execution', async () => {
    login(session('b'))

    const fetchMock = vi.fn()
    vi.stubGlobal('fetch', fetchMock)

    await expect(
      apiGet('test', session('a').access_token)
    ).rejects.toThrow()

    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('expires a session when refresh is rejected', async () => {
    const first = session('a')
    login(first)

    vi.stubGlobal('fetch', vi.fn(async () =>
      response(null, 401)
    ))

    await expect(
      apiGet('test', first.access_token)
    ).rejects.toThrow()

    expect(readSession()).toBeNull()
  })

  it('preserves the session during temporary server failure', async () => {
    const first = session('a')
    login(first)

    vi.stubGlobal('fetch', vi.fn(async url =>
      String(url).endsWith('/auth/refresh')
        ? response(null, 503)
        : response(null, 401)
    ))

    await expect(
      apiGet('test', first.access_token)
    ).rejects.toThrow()

    expect(readSession()?.user.id).toBe('a')
  })

  it('preserves the session during refresh network failure', async () => {
    const first = session('a')
    login(first)

    vi.stubGlobal('fetch', vi.fn(async url => {
      if (String(url).endsWith('/auth/refresh')) {
        throw new TypeError('Synthetic network failure')
      }
      return response(null, 401)
    }))

    await expect(
      apiGet('test', first.access_token)
    ).rejects.toThrow()

    expect(readSession()?.user.id).toBe('a')
  })

  it('expires the session when the refreshed token is rejected', async () => {
    const first = session('a')
    login(first)

    vi.stubGlobal('fetch', vi.fn(async url =>
      String(url).endsWith('/auth/refresh')
        ? response(session('a', 2))
        : response(null, 401)
    ))

    await expect(
      apiGet('test', first.access_token)
    ).rejects.toThrow()

    expect(readSession()).toBeNull()
  })
})