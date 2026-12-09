import {
  captureSession,
  currentSession,
  isCurrent,
  rotateSession,
  expireSession
} from './session'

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
  applicant_eligibility_raw: string | null
  work_modes: string[] | null
  employment_types: string[] | null
  categories: string[] | null
  required_skills: string[] | null
  experience: { level: string | null; years_min: number | null; years_max: number | null }
  salary: { min: number | null; max: number | null; currency: string | null; period: string | null; has_disclosed_salary: boolean }
  dates: {
    published_at: string | null
    published_at_raw: string | null
    published_at_precision: string | null
    deadline: string | null
    deadline_raw: string | null
    deadline_precision: string | null
    is_deadline_reliable: boolean
  }
  lifecycle: { effective_status: string }
  primary_source_name: string
  primary_source_url: string
  source_count: number
  is_multi_source: boolean
}

export type LearningFeed = PagedResult<Opportunity>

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

export interface InsightsOverview {
  total_canonical_opportunities: number
  active_canonical_opportunities: number
  expired_canonical_opportunities: number
  closed_canonical_opportunities: number
  unknown_status_canonical_opportunities: number
  total_source_listings: number
  multi_source_opportunities: number
  disclosed_salary_opportunities: number
  dataset_scope_note: string
  by_opportunity_type: { label: string; canonical_count: number; active_count: number }[]
  by_experience_level: { label: string; canonical_count: number; active_count: number }[]
}

export interface DataPulseOverview {
  supported_sources_count: number
  total_source_listings: number
  total_canonical_opportunities: number
  multi_source_opportunities: number
  last_successful_collection_at: string | null
  last_validated_warehouse_refresh_at: string | null
  latest_observed_listing_at: string | null
  total_collection_runs: number
  completed_collection_runs: number
  failed_collection_runs: number
  orchestration_status: string
}

export interface DataPulseSource {
  source_name: string
  source_display_name: string
  collection_approach: string
  total_source_listings: number
  canonical_opportunities_contributed: number
  primary_canonical_opportunities: number
  total_runs: number
  completed_runs: number
  failed_runs: number
  total_records_received: number
  total_records_invalid_reported: number
  total_invalid_records_persisted: number
  latest_run_started_at: string | null
  latest_run_status: string | null
  latest_seen_at: string | null
}

export interface DataPulseRun {
  run_id: string
  source_name: string
  collection_scope: string
  collection_mode: string
  run_status: string
  started_at: string
  finished_at: string | null
  run_duration_seconds: number | null
  records_received: number
  records_inserted: number
  records_updated: number
  records_unchanged: number
  records_invalid: number
}

export interface DataPulseFreshness {
  warehouse_lifecycle_evaluated_at: string | null
  latest_collected_at: string | null
  latest_seen_at: string | null
  recent_runs: DataPulseRun[]
}

export interface WarehouseFreshness {
  is_reachable: boolean
  latest_lifecycle_evaluated_at: string | null
  canonical_opportunity_count: number | null
  error_message: string | null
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
let refreshInFlight: {
  generation: number
  promise: Promise<AuthSession | null>
} | null = null

async function refreshSession(
  session: AuthSession,
  generation: number
) {
  if (!isCurrent(generation)) return null

  const current = currentSession().session

  if (current && current.access_token !== session.access_token) {
    return current
  }

  if (refreshInFlight?.generation === generation) {
    return refreshInFlight.promise
  }

  const operation = {
    generation,
    promise: Promise.resolve<AuthSession | null>(null)
  }

  operation.promise = Promise.resolve().then(async () => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: session.refresh_token }),
      })

      if (response.status === 400 || response.status === 401 ||
          response.status === 403) {
        expireSession(generation)
        return null
      }

      if (!response.ok) {
        throw new Error('Session refresh temporarily unavailable.')
      }

      const payload = await response.json() as ApiEnvelope<AuthSession>

      if (!payload.success || !payload.data) {
        throw new Error('Invalid session refresh response.')
      }

      return rotateSession(generation, session, payload.data)
        ? payload.data
        : null
    } finally {
      if (refreshInFlight === operation) refreshInFlight = null
    }
  })

  refreshInFlight = operation
  return operation.promise
}

async function authorizedFetch(
  path: string,
  token: string,
  init: RequestInit = {}
) {
  const { session, generation } = captureSession(token)

  const url = path.startsWith('/')
    ? `${API_BASE}${path}`
    : `${API_BASE}/api/v1/${path}`

  const send = (accessToken: string) => {
    if (!isCurrent(generation)) {
      throw new Error('Session changed. Please try again.')
    }

    const headers = new Headers(init.headers)
    headers.set('Authorization', `Bearer ${accessToken}`)

    return fetch(url, { ...init, headers })
  }

  let response = await send(session.access_token)

  if (!isCurrent(generation)) {
    throw new Error('Session changed. Please try again.')
  }

  if (response.status === 401) {
    const refreshed = await refreshSession(session, generation)

    if (refreshed && isCurrent(generation)) {
      response = await send(refreshed.access_token)

      if (response.status === 401 &&
          currentSession().session?.access_token === refreshed.access_token) {
        expireSession(generation)
      }
    }
  }

  if (!isCurrent(generation)) {
    throw new Error('Session changed. Please try again.')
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
