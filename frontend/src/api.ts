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

export interface PagedResult<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  has_next_page: boolean
}

export interface Opportunity {
  opportunity_id: string
  title: string
  organization: string | null
  opportunity_type: string
  location: { display: string | null; city: string | null; country: string | null }
  work_modes: string[] | null
  employment_types: string[] | null
  categories: string[] | null
  required_skills: string[] | null
  experience: { level: string | null; years_min: number | null; years_max: number | null }
  salary: { min: number | null; max: number | null; currency: string | null; period: string | null; has_disclosed_salary: boolean }
  dates: { published_at: string | null; deadline: string | null }
  lifecycle: { effective_status: string }
  primary_source_name: string
  primary_source_url: string
  source_count: number
  is_multi_source: boolean
}

export interface OpportunityDetail extends Opportunity {
  description: string | null
  requirements: string | null
  education_level: string | null
  sources: { primary_source_name: string; primary_source_url: string; source_count: number; all_source_urls: { source_name: string; source_url: string; is_primary_source: boolean }[] }
}

export interface OpportunityFilters {
  opportunity_types: { value: string; count: number }[]
  work_modes: { value: string; count: number }[]
  employment_types: { value: string; count: number }[]
  experience_levels: { value: string; count: number }[]
  statuses: { value: string; count: number }[]
  categories: { key: string; name: string; active_count: number; total_count: number }[]
  locations: { key: string; name: string; active_count: number; total_count: number }[]
  sources: { source_name: string; display_name: string; canonical_count: number }[]
}

export interface MatchFactor {
  score: number | null
  weight: number
  is_evaluated: boolean
  reason: string | null
}

export interface RecommendationMatch {
  opportunity_id: string
  overall_score: number | null
  is_evaluable: boolean
  applied_weight_total: number
  factors: {
    skills: MatchFactor
    career_interest: MatchFactor
    experience: MatchFactor
    location: MatchFactor
    work_mode: MatchFactor
  }
  matching_skills: string[]
  missing_skills: string[]
  recommendation_reasons: string[]
  unknown_information: string[]
}

export interface RecommendedOpportunity {
  opportunity: Opportunity
  match: RecommendationMatch
}

export interface RecommendationFeed {
  is_personalized: boolean
  fallback_reason: string | null
  results: PagedResult<RecommendedOpportunity>
}

export interface CareerProfile {
  user_id: string
  full_name: string
  experience_level: string | null
  preferred_location: string | null
  education_level: string | null
  about_me: string | null
  linkedin_url: string | null
  portfolio_url: string | null
  preferred_work_modes: string[]
  preferred_employment_types: string[]
  preferred_opportunity_types: string[]
  career_interests: string[]
  target_roles: string[]
  preferred_category_keys: string[]
  skills: UserSkill[]
  updated_at: string
}

export interface UserSkill {
  skill_key: string
  skill_name: string
  proficiency_level: string | null
  added_at: string
}

export interface SkillCatalogItem {
  skill_key: string
  skill_name: string
  skill_group: string | null
  canonical_opportunity_count: number
  active_opportunity_count: number
}

export interface CategoryCatalogItem {
  category_key: string
  category_name: string
  canonical_opportunity_count: number
  active_opportunity_count: number
}

export interface OpportunityFit {
  opportunity_id: string
  overall_score: number | null
  is_evaluable: boolean
  applied_weight_total: number
  factors: Record<string, { score: number | null; weight: number; is_evaluated: boolean; reason: string | null }>
  matching_skills: string[]
  missing_skills: string[]
  recommendation_reasons: string[]
  unknown_information: string[]
}

export interface OpportunitySkillGap {
  opportunity_id: string
  opportunity_title: string
  has_required_skills_data: boolean
  total_required_skills: number
  matching_count: number
  missing_count: number
  coverage_ratio: number | null
  matching_skills: string[]
  missing_skills: string[]
  user_skills: string[]
  note: string | null
}

export interface SavedOpportunity {
  id: string
  opportunity_id: string
  primary_source_listing_id: string
  saved_at: string
  notes: string | null
  application_status: string
  canonical_id_shifted: boolean
  opportunity: OpportunityDetail | null
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')
const SESSION_KEY = 'matchpoint.auth.session'
let refreshInFlight: Promise<AuthSession | null> | null = null

function storedSession() {
  try {
    return JSON.parse(localStorage.getItem(SESSION_KEY) ?? sessionStorage.getItem(SESSION_KEY) ?? 'null') as AuthSession | null
  } catch {
    return null
  }
}

function saveRefreshedSession(session: AuthSession) {
  const remember = localStorage.getItem(SESSION_KEY) !== null
  const serialized = JSON.stringify(session)
  if (remember) localStorage.setItem(SESSION_KEY, serialized)
  else sessionStorage.setItem(SESSION_KEY, serialized)
  window.dispatchEvent(new CustomEvent('matchpoint:session-updated', { detail: session }))
}

async function refreshSession() {
  if (refreshInFlight) return refreshInFlight
  const session = storedSession()
  if (!session?.refresh_token) return null
  refreshInFlight = (async () => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: session.refresh_token }),
      })
      const payload = (await response.json().catch(() => null)) as ApiEnvelope<AuthSession> | null
      if (!response.ok || !payload?.success || !payload.data) return null
      saveRefreshedSession(payload.data)
      return payload.data
    } catch {
      return null
    } finally {
      refreshInFlight = null
    }
  })()
  return refreshInFlight
}

async function authorizedFetch(path: string, token: string, init: RequestInit = {}) {
  const currentToken = storedSession()?.access_token ?? token
  const send = (accessToken: string) => fetch(`${API_BASE}/api/v1/${path}`, {
    ...init,
    headers: { ...init.headers, Authorization: `Bearer ${accessToken}` },
  })
  let response = await send(currentToken)
  if (response.status === 401 && storedSession()?.refresh_token) {
    const refreshed = await refreshSession()
    if (refreshed) response = await send(refreshed.access_token)
    else {
      localStorage.removeItem(SESSION_KEY)
      sessionStorage.removeItem(SESSION_KEY)
      window.dispatchEvent(new Event('matchpoint:session-expired'))
    }
  }
  return response
}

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

export async function apiGet<T>(path: string, token: string, signal?: AbortSignal): Promise<T> {
  let response: Response
  try {
    response = await authorizedFetch(path, token, { signal })
  } catch {
    throw new Error('Could not reach MATCHPOINT. Check your connection and try again.')
  }
  const payload = (await response.json().catch(() => null)) as ApiEnvelope<T> | null
  if (!response.ok || !payload?.success || payload.data === null) {
    throw new Error(payload?.error?.message ?? `The request failed (${response.status}). Please try again.`)
  }
  return payload.data
}

export async function apiWrite<T>(path: string, token: string, method: 'POST' | 'PUT' | 'PATCH' | 'DELETE', body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await authorizedFetch(path, token, {
      method,
      headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    })
  } catch {
    throw new Error('Could not reach MATCHPOINT. Check your connection and try again.')
  }
  const payload = (await response.json().catch(() => null)) as ApiEnvelope<T> | null
  if (!response.ok || !payload?.success || payload.data === null) {
    throw new Error(payload?.error?.message ?? `The request failed (${response.status}). Please try again.`)
  }
  return payload.data
}
