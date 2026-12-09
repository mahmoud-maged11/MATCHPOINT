import type { CareerProfile, SavedOpportunity } from '../api'

export interface ProfileCompletenessItem {
  key: string
  label: string
}

export interface ProfileCompletenessSummary {
  completed: number
  total: number
  percentage: number
  missing: ProfileCompletenessItem[]
}

export interface SavedStatusCount {
  status: string
  label: string
  count: number
}

const PROFILE_COMPLETENESS_FIELDS: ReadonlyArray<{
  key: string
  label: string
  isPresent: (profile: CareerProfile) => boolean
}> = [
  { key: 'full_name', label: 'Full name', isPresent: profile => profile.full_name.trim().length > 0 },
  { key: 'experience_level', label: 'Experience level', isPresent: profile => Boolean(profile.experience_level?.trim()) },
  { key: 'preferred_location', label: 'Preferred location', isPresent: profile => Boolean(profile.preferred_location?.trim()) },
  { key: 'education_level', label: 'Education level', isPresent: profile => Boolean(profile.education_level?.trim()) },
  { key: 'about_me', label: 'About me', isPresent: profile => Boolean(profile.about_me?.trim()) },
  { key: 'linkedin_url', label: 'LinkedIn profile', isPresent: profile => Boolean(profile.linkedin_url?.trim()) },
  { key: 'portfolio_url', label: 'Portfolio or website', isPresent: profile => Boolean(profile.portfolio_url?.trim()) },
  { key: 'preferred_work_modes', label: 'Work modes', isPresent: profile => (profile.preferred_work_modes?.length ?? 0) > 0 },
  { key: 'preferred_employment_types', label: 'Employment types', isPresent: profile => (profile.preferred_employment_types?.length ?? 0) > 0 },
  { key: 'preferred_opportunity_types', label: 'Opportunity types', isPresent: profile => (profile.preferred_opportunity_types?.length ?? 0) > 0 },
  { key: 'career_interests', label: 'Career interests', isPresent: profile => (profile.career_interests?.length ?? 0) > 0 },
  { key: 'target_roles', label: 'Target roles', isPresent: profile => (profile.target_roles?.length ?? 0) > 0 },
  { key: 'preferred_category_keys', label: 'Career categories', isPresent: profile => (profile.preferred_category_keys?.length ?? 0) > 0 },
  { key: 'skills', label: 'Skills', isPresent: profile => (profile.skills?.length ?? 0) > 0 },
]

const STATUS_LABELS: Record<string, string> = {
  saved: 'Saved',
  applied: 'Applied',
  interviewing: 'Interviewing',
  offered: 'Offered',
  rejected: 'Rejected',
  withdrawn: 'Withdrawn',
}

const STATUS_ORDER = ['saved', 'applied', 'interviewing', 'offered', 'rejected', 'withdrawn']

/**
 * Computes profile completeness client-side from the 13 CareerProfile fields plus skills.length.
 */
export function computeProfileCompleteness(profile: CareerProfile): ProfileCompletenessSummary {
  const missing: ProfileCompletenessItem[] = []
  let completed = 0

  for (const field of PROFILE_COMPLETENESS_FIELDS) {
    if (field.isPresent(profile)) {
      completed += 1
    } else {
      missing.push({ key: field.key, label: field.label })
    }
  }

  const total = PROFILE_COMPLETENESS_FIELDS.length
  const percentage = Math.round((completed / total) * 100)

  return { completed, total, percentage, missing }
}

/**
 * Counts saved opportunities by application_status and returns only non-zero entries.
 */
export function summarizeSavedStatuses(items: SavedOpportunity[]): SavedStatusCount[] {
  const counts = new Map<string, number>()

  for (const item of items) {
    const status = (item.application_status || 'saved').toLowerCase()
    counts.set(status, (counts.get(status) ?? 0) + 1)
  }

  const orderedKeys = [
    ...STATUS_ORDER.filter(status => (counts.get(status) ?? 0) > 0),
    ...[...counts.keys()].filter(status => !STATUS_ORDER.includes(status)).sort(),
  ]

  return orderedKeys.map(status => ({
    status,
    label: STATUS_LABELS[status] ?? status.replace(/[_-]+/g, ' ').replace(/\b\w/g, c => c.toUpperCase()),
    count: counts.get(status) ?? 0,
  }))
}

/**
 * Formats an ISO timestamp for dashboard cards, returning a clear fallback when null/invalid.
 */
export function formatDashboardTimestamp(value: string | null | undefined, emptyLabel = 'Not recorded'): string {
  if (!value) return emptyLabel
  const date = new Date(value)
  if (Number.isNaN(date.valueOf())) return value
  return new Intl.DateTimeFormat('en', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  }).format(date)
}
