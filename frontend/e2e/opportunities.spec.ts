import { test, expect } from '@playwright/test'

const key = 'matchpoint.auth.session'

test('opportunities cards and detail dialog display salary period, deadline reliability, and eligibility honestly', async ({ page }) => {
  const reliableOpp = {
    opportunity_id: '11111111-1111-1111-1111-111111111111',
    title: 'Backend Engineer',
    organization: 'Nile Systems',
    opportunity_type: 'job',
    location: { display: 'Cairo, Egypt', city: 'Cairo', country: 'Egypt' },
    applicant_eligibility_raw: 'Open to Egyptian residents',
    work_modes: ['hybrid'],
    employment_types: ['full_time'],
    categories: ['Software Engineering'],
    required_skills: ['C#'],
    experience: { level: 'mid_level', years_min: 2, years_max: 4 },
    salary: { min: 12000, max: 18000, currency: 'EGP', period: 'monthly', has_disclosed_salary: true },
    dates: {
      published_at: '2026-12-01T00:00:00Z',
      published_at_raw: '2026-12-01',
      published_at_precision: 'day',
      deadline: '2026-12-25T00:00:00Z',
      deadline_raw: '25 Dec 2026',
      deadline_precision: 'day',
      is_deadline_reliable: true,
    },
    lifecycle: { effective_status: 'active' },
    primary_source_name: 'wuzzuf',
    primary_source_url: 'https://wuzzuf.net/jobs/p/1',
    source_count: 1,
    is_multi_source: false,
  }

  const unreliableOpp = {
    opportunity_id: '22222222-2222-2222-2222-222222222222',
    title: 'Data Analyst',
    organization: 'Delta Analytics',
    opportunity_type: 'job',
    location: { display: 'Remote', city: null, country: 'Egypt' },
    applicant_eligibility_raw: null,
    work_modes: ['remote'],
    employment_types: ['full_time'],
    categories: ['Data'],
    required_skills: ['SQL'],
    experience: { level: 'junior', years_min: 1, years_max: 2 },
    salary: { min: 10000, max: 14000, currency: 'EGP', period: null, has_disclosed_salary: true },
    dates: {
      published_at: '2026-12-02T00:00:00Z',
      published_at_raw: null,
      published_at_precision: 'day',
      deadline: '2026-12-31T00:00:00Z',
      deadline_raw: 'End of month',
      deadline_precision: 'month',
      is_deadline_reliable: false,
    },
    lifecycle: { effective_status: 'active' },
    primary_source_name: 'forasna',
    primary_source_url: 'https://forasna.com/jobs/2',
    source_count: 1,
    is_multi_source: false,
  }

  await page.addInitScript(({ key }) => {
    localStorage.setItem(
      key,
      JSON.stringify({
        access_token: 'synthetic-access-opps',
        refresh_token: 'synthetic-refresh-opps',
        expires_at: '2099-01-01T00:00:00Z',
        user: {
          id: 'opps-user-1',
          email: 'opps@example.test',
          full_name: 'Opps User',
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

    if (url.pathname === '/api/v1/opportunities') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            items: [reliableOpp, unreliableOpp],
            total: 2,
            page: 1,
            page_size: 12,
            has_next_page: false,
          },
          error: null,
        }),
      })
      return
    }

    if (url.pathname === `/api/v1/opportunities/${unreliableOpp.opportunity_id}`) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            ...unreliableOpp,
            description: 'Analyze operational data.',
            requirements: null,
            education_level: null,
            sources: {
              primary_source_name: 'forasna',
              primary_source_url: 'https://forasna.com/jobs/2',
              source_count: 1,
              all_source_urls: [],
            },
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

  await page.goto('/app/explore')

  // Reliable deadline chip shown only on reliable card.
  await expect(page.getByText('Deadline: Dec 25, 2026')).toBeVisible()
  await expect(page.getByText('Deadline: Dec 31, 2026')).toHaveCount(0)
  await expect(page.getByText('EGP 12,000–18,000 per month')).toBeVisible()

  // Open detail dialog for unreliable/null-eligibility opportunity.
  await page.getByText('Data Analyst').click()
  const dialog = page.getByRole('dialog', { name: 'Opportunity details' })
  await expect(dialog.getByText('Precision: month · Source: End of month')).toBeVisible()
  await expect(dialog.getByText('Source deadline may be unreliable')).toBeVisible()
  await expect(dialog.getByText('Not specified by the source')).toBeVisible()
})
