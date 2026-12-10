import { describe, expect, it } from 'vitest'
import type { CareerProfile, SavedOpportunity } from '../src/api'
import {
  computeProfileCompleteness,
  summarizeSavedStatuses,
} from '../src/lib/dashboard'

function makeProfile(overrides: Partial<CareerProfile> = {}): CareerProfile {
  return {
    user_id: 'user-1',
    full_name: 'Nadia Hassan',
    experience_level: null,
    preferred_location: null,
    education_level: null,
    about_me: null,
    linkedin_url: null,
    portfolio_url: null,
    preferred_work_modes: [],
    preferred_employment_types: [],
    preferred_opportunity_types: [],
    career_interests: [],
    target_roles: [],
    preferred_category_keys: [],
    skills: [],
    updated_at: '2026-12-09T10:00:00Z',
    ...overrides,
  }
}

function makeSaved(id: string, status: string): SavedOpportunity {
  return {
    id,
    opportunity_id: `opp-${id}`,
    primary_source_listing_id: `src-${id}`,
    saved_at: '2026-12-09T10:00:00Z',
    notes: null,
    application_status: status,
    canonical_id_shifted: false,
    opportunity: null,
  }
}

describe('Dashboard helpers', () => {
  it('computes profile completeness across all 14 items', () => {
    const partial = computeProfileCompleteness(
      makeProfile({
        experience_level: 'mid_level',
        preferred_location: 'Cairo',
        skills: [
          {
            skill_key: 'skill_sql',
            skill_name: 'SQL',
            proficiency_level: 'advanced',
            added_at: '2026-12-09T10:00:00Z',
          },
        ],
      })
    )

    expect(partial.total).toBe(14)
    expect(partial.completed).toBe(4)
    expect(partial.percentage).toBe(29)
    expect(partial.missing).toHaveLength(10)
    expect(partial.missing.some(item => item.key === 'about_me')).toBe(true)

    const complete = computeProfileCompleteness(
      makeProfile({
        experience_level: 'senior',
        preferred_location: 'Remote',
        education_level: 'BSc Computer Science',
        about_me: 'Backend engineer',
        linkedin_url: 'https://linkedin.com/in/nadia',
        portfolio_url: 'https://nadia.dev',
        preferred_work_modes: ['remote'],
        preferred_employment_types: ['full_time'],
        preferred_opportunity_types: ['job'],
        career_interests: ['Backend Systems'],
        target_roles: ['Software Engineer'],
        preferred_category_keys: ['software_engineering'],
        skills: [
          {
            skill_key: 'skill_csharp',
            skill_name: 'C#',
            proficiency_level: 'expert',
            added_at: '2026-12-09T10:00:00Z',
          },
        ],
      })
    )

    expect(complete.completed).toBe(14)
    expect(complete.percentage).toBe(100)
    expect(complete.missing).toEqual([])
  })

  it('counts only non-zero saved application statuses in deterministic order', () => {
    expect(summarizeSavedStatuses([])).toEqual([])

    const counts = summarizeSavedStatuses([
      makeSaved('1', 'interviewing'),
      makeSaved('2', 'saved'),
      makeSaved('3', 'saved'),
      makeSaved('4', 'applied'),
    ])

    expect(counts).toEqual([
      { status: 'saved', label: 'Saved', count: 2 },
      { status: 'applied', label: 'Applied', count: 1 },
      { status: 'interviewing', label: 'Interviewing', count: 1 },
    ])
  })
})


describe('Dashboard regression coverage', () => {
  it('does not count empty profile fields as complete', () => {
    const result = computeProfileCompleteness(
      makeProfile({ full_name: '   ' })
    )

    expect(result.total).toBe(14)
    expect(result.completed).toBe(0)
    expect(result.percentage).toBe(0)
    expect(result.missing).toHaveLength(14)
  })

  it('formats unknown application tracking values for display', () => {
    expect(summarizeSavedStatuses([
      makeSaved('1', 'interview_scheduled'),
    ])).toEqual([
      {
        status: 'interview_scheduled',
        label: 'Interview Scheduled',
        count: 1,
      },
    ])
  })
})
