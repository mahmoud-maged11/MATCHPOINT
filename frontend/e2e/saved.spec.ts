import { test, expect } from '@playwright/test'

const key = 'matchpoint.auth.session'

test('saved opportunities status select and notes editing persist and surface API errors inline', async ({ page }) => {
  let savedRecord = {
    id: 'saved-row-1',
    opportunity_id: '11111111-1111-1111-1111-111111111111',
    primary_source_listing_id: '22222222-2222-2222-2222-222222222222',
    saved_at: '2026-12-09T09:00:00Z',
    notes: null as string | null,
    application_status: 'saved',
    canonical_id_shifted: false,
    opportunity: {
      opportunity_id: '11111111-1111-1111-1111-111111111111',
      title: 'Senior Backend Engineer',
      organization: 'MatchPoint Labs',
      opportunity_type: 'job',
      location: { display: 'Cairo, Egypt', city: 'Cairo', country: 'Egypt' },
      work_modes: ['hybrid'],
      employment_types: ['full_time'],
      categories: ['Software Engineering'],
      required_skills: ['C#'],
      experience: { level: 'senior', years_min: 4, years_max: 7 },
      salary: { min: 30000, max: 45000, currency: 'EGP', period: 'monthly', has_disclosed_salary: true },
      dates: { published_at: '2026-12-01T00:00:00Z', deadline: null },
      lifecycle: { effective_status: 'active' },
      primary_source_name: 'wuzzuf',
      primary_source_url: 'https://wuzzuf.net/jobs/p/123',
      source_count: 1,
      is_multi_source: false,
      description: null,
      requirements: null,
      education_level: null,
      sources: {
        primary_source_name: 'wuzzuf',
        primary_source_url: 'https://wuzzuf.net/jobs/p/123',
        source_count: 1,
        all_source_urls: [],
      },
    },
  }

  let removed = false

  await page.addInitScript(({ key }) => {
    localStorage.setItem(
      key,
      JSON.stringify({
        access_token: 'synthetic-access-saved',
        refresh_token: 'synthetic-refresh-saved',
        expires_at: '2099-01-01T00:00:00Z',
        user: {
          id: 'saved-user-1',
          email: 'saved@example.test',
          full_name: 'Saved User',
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

    if (url.pathname === '/api/v1/users/me/saved') {
      const items = removed ? [] : [savedRecord]
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            items,
            total: items.length,
            page: 1,
            page_size: 100,
            has_next_page: false,
          },
          error: null,
        }),
      })
      return
    }

    if (url.pathname === `/api/v1/users/me/saved/${savedRecord.opportunity_id}`) {
      if (route.request().method() === 'PUT') {
        const body = route.request().postDataJSON() as { application_status?: string | null; notes?: string | null }
        if (typeof body.notes === 'string' && body.notes.length > 2000) {
          await route.fulfill({
            status: 400,
            contentType: 'application/json',
            body: JSON.stringify({
              success: false,
              data: null,
              error: {
                code: 'VALIDATION_ERROR',
                message: 'Notes cannot exceed 2000 characters.',
              },
            }),
          })
          return
        }

        savedRecord = {
          ...savedRecord,
          application_status: body.application_status ?? savedRecord.application_status,
          notes: body.notes ?? savedRecord.notes,
        }

        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ success: true, data: savedRecord, error: null }),
        })
        return
      }

      if (route.request().method() === 'DELETE') {
        removed = true
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ success: true, data: { message: 'Saved opportunity removed.' }, error: null }),
        })
        return
      }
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

  await page.goto('/app/saved')

  const statusSelect = page.getByLabel('Application status for Senior Backend Engineer')
  await expect(statusSelect).toHaveValue('saved')

  await statusSelect.selectOption('interviewing')
  await expect(page.getByText('Status updated.')).toBeVisible()

  await page.reload()
  await expect(page.getByLabel('Application status for Senior Backend Engineer')).toHaveValue('interviewing')

  await page.getByRole('button', { name: 'Add notes' }).click()
  const notesBox = page.getByLabel('Notes for Senior Backend Engineer')

  // 2001 characters rejected with API error and user's edit preserved.
  const tooLong = 'x'.repeat(2001)
  await notesBox.fill(tooLong)
  await page.getByRole('button', { name: 'Save notes' }).click()
  await expect(page.getByText('Notes cannot exceed 2000 characters.')).toBeVisible()
  await expect(notesBox).toHaveValue(tooLong)

  // Valid notes persist across reload.
  await notesBox.fill('Technical interview scheduled for Thursday.')
  await page.getByRole('button', { name: 'Save notes' }).click()
  await expect(page.getByText('Notes saved.')).toBeVisible()

  await page.reload()
  await expect(page.getByLabel('Notes for Senior Backend Engineer')).toHaveValue(
    'Technical interview scheduled for Thursday.'
  )

  // Remove flow still works.
  await page.getByRole('button', { name: 'Remove' }).click()
  await expect(page.getByText('Your shortlist is ready')).toBeVisible()
})
