import { test, expect, type Page } from '@playwright/test'

const key = 'matchpoint.auth.session'

function makeSession(userId: string, fullName: string) {
  return {
    access_token: `synthetic-access-${userId}`,
    refresh_token: `synthetic-refresh-${userId}`,
    expires_at: '2099-01-01T00:00:00Z',
    user: {
      id: userId,
      email: `${userId}@example.test`,
      full_name: fullName,
      created_at: '2026-01-01T00:00:00Z',
      last_login_at: '2026-12-09T09:30:00Z',
    },
  }
}

async function seedSession(page: Page, userId: string, fullName: string) {
  await page.addInitScript(({ key, value }) => {
    if (!localStorage.getItem(key)) {
      localStorage.setItem(key, JSON.stringify(value))
    }
  }, { key, value: makeSession(userId, fullName) })
}

test('dashboard renders live data from all six endpoints and handles empty/error states independently', async ({ page }) => {
  await seedSession(page, 'dash-user-1', 'Salma Adel')

  let insightsFailuresRemaining = 2

  await page.route('**/*', async route => {
    const url = new URL(route.request().url())
    if (url.hostname !== '127.0.0.1') {
      await route.abort()
      return
    }

    if (url.pathname === '/api/v1/users/me') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            id: 'dash-user-1',
            email: 'dash-user-1@example.test',
            full_name: 'Salma Adel',
            created_at: '2026-01-01T00:00:00Z',
            last_login_at: '2026-12-09T09:30:00Z',
          },
          error: null,
        }),
      })
      return
    }

    if (url.pathname === '/api/v1/users/me/profile') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            user_id: 'dash-user-1',
            full_name: 'Salma Adel',
            experience_level: 'mid_level',
            preferred_location: 'Cairo, Egypt',
            education_level: null,
            about_me: null,
            linkedin_url: null,
            portfolio_url: null,
            preferred_work_modes: ['hybrid'],
            preferred_employment_types: [],
            preferred_opportunity_types: ['job'],
            career_interests: [],
            target_roles: [],
            preferred_category_keys: [],
            skills: [{ skill_key: 'skill_ts', skill_name: 'TypeScript', proficiency_level: 'advanced', added_at: '2026-12-09T00:00:00Z' }],
            updated_at: '2026-12-09T09:30:00Z',
          },
          error: null,
        }),
      })
      return
    }

    if (url.pathname === '/api/v1/users/me/saved') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            items: [
              { id: 's1', opportunity_id: 'o1', primary_source_listing_id: 'l1', saved_at: '2026-12-09T09:00:00Z', notes: null, application_status: 'applied', canonical_id_shifted: false, opportunity: null },
              { id: 's2', opportunity_id: 'o2', primary_source_listing_id: 'l2', saved_at: '2026-12-09T09:00:00Z', notes: null, application_status: 'saved', canonical_id_shifted: false, opportunity: null },
            ],
            total: 2,
            page: 1,
            page_size: 100,
            has_next_page: false,
          },
          error: null,
        }),
      })
      return
    }

    if (url.pathname === '/api/v1/recommendations') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            is_personalized: false,
            fallback_reason: 'Add target roles to improve recommendation ranking.',
            results: {
              items: [
                {
                  opportunity: {
                    opportunity_id: 'opp-rec-1',
                    title: 'Frontend Engineer (React)',
                    organization: 'Nile Tech',
                    opportunity_type: 'job',
                    location: { display: 'Cairo, Egypt', city: 'Cairo', country: 'Egypt' },
                    work_modes: ['hybrid'],
                    employment_types: ['full_time'],
                    categories: ['Software Engineering'],
                    required_skills: ['TypeScript', 'React'],
                    experience: { level: 'mid_level', years_min: 2, years_max: 4 },
                    salary: { min: null, max: null, currency: null, period: null, has_disclosed_salary: false },
                    dates: { published_at: '2026-12-08T00:00:00Z', deadline: null },
                    lifecycle: { effective_status: 'active' },
                    primary_source_name: 'wuzzuf',
                    primary_source_url: 'https://example.test/job/1',
                    source_count: 1,
                    is_multi_source: false,
                  },
                  match: {
                    opportunity_id: 'opp-rec-1',
                    overall_score: 0.82,
                    is_evaluable: true,
                    applied_weight_total: 0.65,
                    factors: {
                      skills: { score: 0.9, weight: 0.45, is_evaluated: true, reason: 'Matches TypeScript' },
                      career_interest: { score: null, weight: 0.2, is_evaluated: false, reason: null },
                      experience: { score: 1.0, weight: 0.15, is_evaluated: true, reason: 'Matches mid_level' },
                      location: { score: 1.0, weight: 0.1, is_evaluated: true, reason: 'Matches Cairo' },
                      work_mode: { score: 1.0, weight: 0.1, is_evaluated: true, reason: 'Matches hybrid' },
                    },
                    matching_skills: ['TypeScript'],
                    missing_skills: ['React'],
                    recommendation_reasons: ['Matches TypeScript and hybrid preference'],
                    unknown_information: ['Career interests not set'],
                  },
                },
              ],
              total: 1,
              page: 1,
              page_size: 3,
              has_next_page: false,
            },
          },
          error: null,
        }),
      })
      return
    }

    if (url.pathname === '/api/v1/insights/overview') {
      if (insightsFailuresRemaining > 0) {
        insightsFailuresRemaining -= 1
        await route.fulfill({
          status: 500,
          contentType: 'application/json',
          body: JSON.stringify({
            success: false,
            data: null,
            error: { code: 'INSIGHTS_UNAVAILABLE', message: 'Insights query timed out.' },
          }),
        })
        return
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            total_canonical_opportunities: 22164,
            active_canonical_opportunities: 18420,
            expired_canonical_opportunities: 2000,
            closed_canonical_opportunities: 1000,
            unknown_status_canonical_opportunities: 744,
            total_source_listings: 22202,
            multi_source_opportunities: 38,
            disclosed_salary_opportunities: 3120,
            dataset_scope_note: 'Eligible Gold layer opportunities.',
            by_opportunity_type: [],
            by_experience_level: [],
          },
          error: null,
        }),
      })
      return
    }

    if (url.pathname === '/api/v1/data-pulse') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            supported_sources_count: 7,
            total_source_listings: 22202,
            total_canonical_opportunities: 22164,
            multi_source_opportunities: 38,
            last_successful_collection_at: '2026-12-09T08:00:00Z',
            last_validated_warehouse_refresh_at: '2026-12-09T08:15:00Z',
            latest_observed_listing_at: '2026-12-09T07:55:00Z',
            total_collection_runs: 14,
            completed_collection_runs: 13,
            failed_collection_runs: 1,
            orchestration_status: 'healthy',
          },
          error: null,
        }),
      })
      return
    }

    if (url.pathname.startsWith('/api/')) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ success: true, data: null, error: null }),
      })
      return
    }

    await route.continue()
  })

  await page.goto('/app')

  await expect(page.getByRole('heading', { name: /Welcome back, Salma Adel/i })).toBeVisible()
  await expect(page.getByText('43%')).toBeVisible()
  await expect(page.getByText('6 of 14 fields')).toBeVisible()
  await expect(page.getByText('Applied').first()).toBeVisible()
  await expect(page.getByText('Frontend Engineer (React)')).toBeVisible()
  await expect(page.getByText('Add target roles to improve recommendation ranking.')).toBeVisible()
  await expect(page.getByText('22,164').first()).toBeVisible()

  // One failed endpoint must not blank the page; retry recovers that block alone.
  await expect(page.getByText('Insights query timed out.')).toBeVisible()
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByText('18,420')).toBeVisible()

  await page.getByRole('link', { name: 'Update profile', exact: true }).click()
  await expect(page).toHaveURL(/\/app\/profile$/)
  await page.goto('/app')
  await expect(page.getByRole('heading', { name: /Welcome back, Salma Adel/i })).toBeVisible()

  // Switch accounts via storage event and confirm previous user's identity disappears.
  const second = makeSession('dash-user-2', 'Omar Khaled')
  await page.route('**/api/v1/users/me', async route => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        success: true,
        data: second.user,
        error: null,
      }),
    })
  })

  await page.evaluate(({ key, value }) => {
    const oldValue = localStorage.getItem(key)
    const newValue = JSON.stringify(value)
    localStorage.setItem(key, newValue)
    window.dispatchEvent(new StorageEvent('storage', {
      key,
      oldValue,
      newValue,
      storageArea: localStorage,
    }))
  }, { key, value: second })

  await expect(page.getByRole('heading', { name: /Welcome back, Omar Khaled/i })).toBeVisible()
  await expect(page.getByText(/Welcome back, Salma Adel/i)).toHaveCount(0)
})
