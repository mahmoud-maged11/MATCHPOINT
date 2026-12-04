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
  preferred_work_modes: string[]
  preferred_employment_types: string[]
  preferred_opportunity_types: string[]
  career_interests: string[]
  target_roles: string[]
  preferred_category_keys: string[]
  skills: { skill_key: string; skill_name: string; proficiency_level: string | null }[]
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

export async function apiGet<T>(path: string, token: string, signal?: AbortSignal): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}/api/v1/${path}`, {
      headers: { Authorization: `Bearer ${token}` },
      signal,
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
