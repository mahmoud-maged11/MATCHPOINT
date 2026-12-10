import type { Opportunity } from '../api'

const SALARY_PERIOD_LABELS: Record<string, string> = {
  hour: 'per hour',
  hourly: 'per hour',
  day: 'per day',
  daily: 'per day',
  week: 'per week',
  weekly: 'per week',
  month: 'per month',
  monthly: 'per month',
  year: 'per year',
  yearly: 'per year',
  annual: 'per year',
  annually: 'per year',
  project: 'per project',
}

export function formatOpportunityDate(value: string): string {
  const date = new Date(value)
  return Number.isNaN(date.valueOf())
    ? value
    : new Intl.DateTimeFormat('en', { day: 'numeric', month: 'short', year: 'numeric' }).format(date)
}

export function formatSalaryWithPeriod(
  min: number | null,
  max: number | null,
  currency: string | null,
  period: string | null = null
): string {
  const amount = min != null && max != null ? `${min.toLocaleString()}–${max.toLocaleString()}` : (min ?? max)?.toLocaleString()
  if (!amount) return 'Salary disclosed'

  const base = `${currency ? `${currency} ` : ''}${amount}`
  const normalizedPeriod = period?.trim().toLowerCase()
  if (!normalizedPeriod || normalizedPeriod === 'unknown') {
    return base
  }

  const periodSuffix = SALARY_PERIOD_LABELS[normalizedPeriod] ?? `per ${normalizedPeriod}`
  return `${base} ${periodSuffix}`
}

export function formatDeadlineDisplay(dates: Opportunity['dates']): {
  primary: string
  meta: string | null
  unreliableWarning: string | null
} {
  const formatted = dates.deadline ? formatOpportunityDate(dates.deadline) : null
  const raw = dates.deadline_raw?.trim() || null
  const precision = dates.deadline_precision?.trim() || null

  const metaParts: string[] = []
  if (precision) metaParts.push(`Precision: ${precision}`)
  if (raw && raw !== formatted) metaParts.push(`Source: ${raw}`)

  const hasDeadlineSignal = Boolean(formatted || raw)
  const unreliableWarning =
    hasDeadlineSignal && !dates.is_deadline_reliable
      ? 'Source deadline may be unreliable'
      : null

  return {
    primary: formatted ?? 'Not specified',
    meta: metaParts.length > 0 ? metaParts.join(' · ') : null,
    unreliableWarning,
  }
}

export function formatEligibilityDisplay(raw: string | null | undefined): string {
  return raw && raw.trim().length > 0 ? raw : 'Not specified by the source'
}
