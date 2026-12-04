export interface ApiEnvelope<T> {
  success: boolean
  data: T | null
  error: { code: string; message: string; details?: Record<string, string[]> } | null
}

export interface AuthUser {
  id: string
  email: string
  full_name: string
  created_at: string
  last_login_at: string | null
}

export interface AuthSession {
  access_token: string
  refresh_token: string
  expires_at: string
  user: AuthUser
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

export async function authRequest<T>(path: string, body: unknown, token?: string): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}/api/v1/auth/${path}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(body),
    })
  } catch {
    throw new Error('Could not reach MATCHPOINT. Check your connection and try again.')
  }

  const payload = (await response.json().catch(() => null)) as ApiEnvelope<T> | null
  if (!response.ok || !payload?.success || !payload.data) {
    const message = payload?.error?.message ?? `The request failed (${response.status}). Please try again.`
    const error = new Error(message) as Error & { details?: Record<string, string[]> }
    error.details = payload?.error?.details
    throw error
  }
  return payload.data
}
