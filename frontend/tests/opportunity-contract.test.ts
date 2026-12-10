import { describe, expect, it } from 'vitest'
import {
  formatDeadlineDisplay,
  formatEligibilityDisplay,
  formatSalaryWithPeriod,
} from '../src/lib/opportunityContract'

describe('Opportunity contract formatting', () => {
  it('appends salary period when present and omits it when null or unknown', () => {
    expect(formatSalaryWithPeriod(12000, 18000, 'EGP', 'monthly')).toBe('EGP 12,000–18,000 per month')
    expect(formatSalaryWithPeriod(12000, 18000, 'EGP', null)).toBe('EGP 12,000–18,000')
    expect(formatSalaryWithPeriod(12000, 18000, 'EGP', 'unknown')).toBe('EGP 12,000–18,000')
  })

  it('formats deadline precision, differing raw text, and reliability warning', () => {
    const reliable = formatDeadlineDisplay({
      published_at: null,
      published_at_raw: null,
      published_at_precision: null,
      deadline: '2026-12-24T00:00:00Z',
      deadline_raw: 'Dec 24, 2026',
      deadline_precision: 'day',
      is_deadline_reliable: true,
    })
    expect(reliable.primary).toBe('Dec 24, 2026')
    expect(reliable.meta).toBe('Precision: day')
    expect(reliable.unreliableWarning).toBeNull()

    const unreliable = formatDeadlineDisplay({
      published_at: null,
      published_at_raw: null,
      published_at_precision: null,
      deadline: '2026-12-31T00:00:00Z',
      deadline_raw: 'End of December',
      deadline_precision: 'month',
      is_deadline_reliable: false,
    })
    expect(unreliable.meta).toBe('Precision: month · Source: End of December')
    expect(unreliable.unreliableWarning).toBe('Source deadline may be unreliable')
  })

  it('renders eligibility verbatim or explicit fallback when missing', () => {
    expect(formatEligibilityDisplay('Egyptian graduates only')).toBe('Egyptian graduates only')
    expect(formatEligibilityDisplay(null)).toBe('Not specified by the source')
    expect(formatEligibilityDisplay('   ')).toBe('Not specified by the source')
  })
})
