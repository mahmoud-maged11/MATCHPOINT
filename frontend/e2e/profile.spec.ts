import { test, expect } from '@playwright/test'

const key = 'matchpoint.auth.session'

test('profile editing updates preferences and skills', async ({ page }) => {
  let storedProfile = {
    user_id: 'profile-user-1',
    full_name: 'Nadia Hassan',
    experience_level: 'junior',
    preferred_location: 'Cairo',
    education_level: 'BSc',
    about_me: 'Initial bio',
    linkedin_url: '',
    portfolio_url: '',
    preferred_work_modes: ['on_site'],
    preferred_employment_types: ['full_time'],
    preferred_opportunity_types: ['job'],
    career_interests: ['Backend'],
    target_roles: ['Backend Engineer'],
    preferred_category_keys: ['software'],
    skills: [],
    updated_at: '2026-12-09T09:00:00Z',
  }

  let storedSkills: Array<{
    skill_key: string
    skill_name: string
    proficiency_level: string | null
    added_at: string
  }> = []

  await page.addInitScript(({ key }) => {
    localStorage.setItem(
      key,
      JSON.stringify({
        access_token: 'synthetic-access-profile',
        refresh_token: 'synthetic-refresh-profile',
        expires_at: '2099-01-01T00:00:00Z',
        user: {
          id: 'profile-user-1',
          email: 'nadia@example.test',
          full_name: 'Nadia Hassan',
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

    if (url.pathname === '/api/v1/users/me/profile') {
      if (route.request().method() === 'PATCH') {
        const body = route.request().postDataJSON() as Record<string, unknown>
        storedProfile = {
          ...storedProfile,
          full_name: String(body.full_name ?? storedProfile.full_name),
          preferred_location: (body.preferred_location as string | null) ?? null,
          about_me: (body.about_me as string | null) ?? null,
        }
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ success: true, data: storedProfile, error: null }),
      })
      return
    }

    if (url.pathname === '/api/v1/users/me/skills') {
      if (route.request().method() === 'POST') {
        const added = {
          skill_key: 'skill_python',
          skill_name: 'Python',
          proficiency_level: 'intermediate',
          added_at: '2026-12-09T10:00:00Z',
        }
        storedSkills = [added]
        await route.fulfill({
          status: 201,
          contentType: 'application/json',
          body: JSON.stringify({ success: true, data: added, error: null }),
        })
        return
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ success: true, data: storedSkills, error: null }),
      })
      return
    }

    if (url.pathname === '/api/v1/skills') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: [
            {
              skill_key: 'skill_python',
              skill_name: 'Python',
              skill_group: 'Languages',
              canonical_opportunity_count: 100,
              active_opportunity_count: 80,
            },
          ],
          error: null,
        }),
      })
      return
    }

    if (url.pathname === '/api/v1/categories') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: [
            {
              category_key: 'software',
              category_name: 'Software Engineering',
              canonical_opportunity_count: 500,
              active_opportunity_count: 350,
            },
          ],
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

  await page.goto('/app/profile')

  await expect(page.locator('input[name="fullName"]')).toHaveValue('Nadia Hassan')
  await page.locator('input[name="preferredLocation"]').fill('Alexandria, Egypt')
  await page.getByRole('button', { name: 'Save profile' }).click()
  await expect(page.getByText('Profile saved. Your recommendations will use these preferences.')).toBeVisible()

  await page.getByPlaceholder('Search skills…').fill('Python')
  await page.getByRole('button', { name: 'Add' }).click()
  await expect(page.getByText('Skill added to your profile.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Remove Python' })).toBeVisible()
})
