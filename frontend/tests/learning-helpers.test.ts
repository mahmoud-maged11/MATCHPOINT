import { describe, expect, it } from 'vitest'
import { buildLearningQueryString, formatLearningDeadline } from '../src/lib/learning'

describe('Learning helpers', () => {
  it('builds query string with supported learning parameters only', () => {
    const query = buildLearningQueryString({
      q: '  python ',
      category: 'data_science',
      source: 'egyincs',
      workMode: 'remote',
      page: 2,
      pageSize: 12,
      sort: 'newest',
    })

    expect(query).toBe(
      'page=2&page_size=12&sort=newest&q=python&category=data_science&source=egyincs&work_mode=remote'
    )
  })

  it('omits empty filters from query string', () => {
    const query = buildLearningQueryString({
      q: '   ',
      category: '',
      source: '',
      workMode: '',
      page: 1,
      sort: 'newest',
    })

    expect(query).toBe('page=1&page_size=12&sort=newest')
  })

  it('formats learning deadlines honestly without inventing missing dates', () => {
    const missing = formatLearningDeadline({
      published_at: null,
      published_at_raw: null,
      published_at_precision: null,
      deadline: null,
      deadline_raw: null,
      deadline_precision: null,
      is_deadline_reliable: true,
    })

    expect(missing).toEqual({
      text: 'Not provided',
      note: null,
      isReliable: true,
    })

    const unreliable = formatLearningDeadline({
      published_at: null,
      published_at_raw: null,
      published_at_precision: null,
      deadline: '2026-12-31T00:00:00Z',
      deadline_raw: 'Late Dec 2026',
      deadline_precision: 'month',
      is_deadline_reliable: false,
    })

    expect(unreliable.isReliable).toBe(false)
    expect(unreliable.note).toContain('precision: month')
    expect(unreliable.note).toContain('source: Late Dec 2026')
    expect(unreliable.note).toContain('Source deadline may be unreliable')
  })
})
