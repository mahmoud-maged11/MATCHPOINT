import { test, expect } from '@playwright/test'

const key = 'matchpoint.auth.session'

test('learning page renders stubbed training cards and empty state', async ({ page }) => {
  await page.addInitScript(({ key }) => {
    localStorage.setItem(
      key,
      JSON.stringify({
        access_token: 'synthetic-access-learning',
        refresh_token: 'synthetic-refresh-learning',
        expires_at: '2099-01-01T00:00:00Z',
        user: {
          id: 'learning-user-1',
          email: 'learner@example.test',
          full_name: 'Learner User',
          created_at: '2026-01-01T00:00:00Z',
          last_login_at: null,
        },
      })
    )
  }, { key })

  await page.route('**/*', async route => {
    const url = new URL(route.request().url())
    if (url.hostname !== '127.0.0.1') {
      await route.abort()
      return
    }

    if (url.pathname === '/api/v1/opportunities/filters') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            opportunity_types: [],
            work_modes: [{ value: 'remote', count: 12 }],
            employment_types: [],
            experience_levels: [],
            statuses: [],
            categories: [{ key: 'software_engineering', name: 'Software Engineering', active_count: 10, total_count: 12 }],
            locations: [],
            sources: [{ source_name: 'egyincs', display_name: 'EgyIncs', canonical_count: 12 }],
          },
          error: null,
        }),
      })
      return
    }

    if (url.pathname === '/api/v1/learning') {
      const q = url.searchParams.get('q') ?? ''
      const items = q === 'nonexistent-skill'
        ? []
        : [
            {
              opportunity_id: '55555555-5555-5555-5555-555555555555',
              title: 'Full-Stack Web Development Bootcamp',
              organization: 'ITIDA',
              opportunity_type: 'training',
              location: { display: 'Online', city: null, country: 'Egypt' },
              applicant_eligibility_raw: 'Egyptian university students and graduates',
              work_modes: ['remote'],
              employment_types: null,
              categories: ['Software Engineering'],
              required_skills: ['React', 'SQL'],
              experience: { level: null, years_min: null, years_max: null },
              salary: { min: null, max: null, currency: null, period: null, has_disclosed_salary: false },
              dates: {
                published_at: '2026-12-01T00:00:00Z',
                published_at_raw: null,
                published_at_precision: 'day',
                deadline: '2026-12-30T00:00:00Z',
                deadline_raw: '30 Dec 2026',
                deadline_precision: 'day',
                is_deadline_reliable: true,
              },
              lifecycle: { effective_status: 'active' },
              primary_source_name: 'egyincs',
              primary_source_url: 'https://egyincs.com/courses/fullstack',
              source_count: 1,
              is_multi_source: false,
            },
          ]

      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            items,
            total: items.length,
            page: 1,
            page_size: 12,
            has_next_page: false,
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

  await page.goto('/app/learning')
  await expect(page.getByText('Full-Stack Web Development Bootcamp')).toBeVisible()
  await expect(page.getByText('Egyptian university students and graduates')).toBeVisible()
  await expect(page.getByRole('link', { name: /Enroll at source/i })).toHaveAttribute(
    'href',
    'https://egyincs.com/courses/fullstack'
  )

  await page.getByPlaceholder('Search courses, bootcamps, skills, or providers…').fill('nonexistent-skill')
  await expect(page.getByText('No training opportunities are published right now.')).toBeVisible()
})
