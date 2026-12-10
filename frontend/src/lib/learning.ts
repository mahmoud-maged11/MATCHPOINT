import type { Opportunity } from '../api'

export interface LearningQueryParams {
  q: string
  category: string
  source: string
  workMode: string
  page: number
  pageSize?: number
  sort: string
}

/**
 * Builds the query string expected by GET /api/v1/learning.
 */
export function buildLearningQueryString(params: LearningQueryParams): string {
  const query = new URLSearchParams({
    page: String(params.page),
    page_size: String(params.pageSize ?? 12),
    sort: params.sort,
  })

  if (params.q.trim()) query.set('q', params.q.trim())
  if (params.category) query.append('category', params.category)
  if (params.source) query.append('source', params.source)
  if (params.workMode) query.append('work_mode', params.workMode)

  return query.toString()
}

/**
 * Formats an opportunity date using an explicit ISO or raw fallback without inventing missing values.
 */
export function formatShortDate(value: string | null | undefined): string | null {
  if (!value) return null
  const date = new Date(value)
  if (Number.isNaN(date.valueOf())) return value
  return new Intl.DateTimeFormat('en', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(date)
}

/**
 * Describes a training deadline honestly, preserving precision, raw text, and reliability warnings.
 */
export function formatLearningDeadline(dates: Opportunity['dates']): {
  text: string
  note: string | null
  isReliable: boolean
} {
  const formatted = formatShortDate(dates.deadline)
  const raw = dates.deadline_raw?.trim() || null

  if (!formatted && !raw) {
    return {
      text: 'Not provided',
      note: null,
      isReliable: dates.is_deadline_reliable,
    }
  }

  const base = formatted ?? raw ?? 'Not provided'
  const details: string[] = []
  if (dates.deadline_precision) details.push(`precision: ${dates.deadline_precision}`)
  if (raw && formatted && raw !== formatted) details.push(`source: ${raw}`)
  if (!dates.is_deadline_reliable) details.push('Source deadline may be unreliable')

  return {
    text: base,
    note: details.length > 0 ? details.join(' · ') : null,
    isReliable: dates.is_deadline_reliable,
  }
}
