import { test, expect, type Page } from '@playwright/test'

const key = 'matchpoint.auth.session'

function session(user = 'browser-test') {
  return {
    access_token: `synthetic-access-${user}`,
    refresh_token: `synthetic-refresh-${user}`,
    expires_at: '2099-01-01T00:00:00Z',
    user: {
      id: user,
      email: `${user}@example.test`,
      full_name: user,
      created_at: '2026-01-01T00:00:00Z',
      last_login_at: null
    }
  }
}

async function seedSession(
  page: Page,
  remember = true,
  user = 'browser-test'
) {
  await page.addInitScript(({ key, value, remember }) => {
    const storage = remember ? localStorage : sessionStorage

    if (!storage.getItem(key)) {
      storage.setItem(key, JSON.stringify(value))
    }
  }, { key, value: session(user), remember })
}

test.beforeEach(async ({ page }) => {
  await page.route('**/*', async route => {
    const url = new URL(route.request().url())

    if (url.hostname !== '127.0.0.1') {
      await route.abort()
      return
    }

    if (url.pathname.startsWith('/api/')) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: null,
          error: null
        })
      })
      return
    }

    await route.continue()
  })
})

test('authentication page renders', async ({ page }) => {
  await page.goto('/auth')
  await expect(page.locator('input[type="password"]').first())
    .toBeVisible()
})

test('anonymous users cannot access protected routes', async ({ page }) => {
  for (const path of [
    '/app',
    '/app/explore',
    '/app/profile',
    '/app/saved',
    '/app/recommendations',
    '/app/learning',
    '/app/insights',
    '/app/data-pulse'
  ]) {
    await page.goto(path)
    await expect(page).toHaveURL(/\/auth(?:[/?#]|$)/)
  }
})

test('malformed stored session cannot bypass authentication', async ({ page }) => {
  await page.addInitScript(key => {
    localStorage.setItem(key, '{invalid')
  }, key)

  await page.goto('/app')
  await expect(page).toHaveURL(/\/auth(?:[/?#]|$)/)
})

test('remembered session survives page reload', async ({ page }) => {
  await seedSession(page)

  await page.goto('/app')
  await expect(page).toHaveURL(/\/app(?:[/?#]|$)/)

  await page.reload()
  await expect(page).toHaveURL(/\/app(?:[/?#]|$)/)

  expect(await page.evaluate(key =>
    Boolean(localStorage.getItem(key)), key
  )).toBe(true)
})

test('session-only authentication does not persist to local storage', async ({ page }) => {
  await seedSession(page, false)

  await page.goto('/app')
  await expect(page).toHaveURL(/\/app(?:[/?#]|$)/)

  expect(await page.evaluate(key => ({
    local: Boolean(localStorage.getItem(key)),
    session: Boolean(sessionStorage.getItem(key))
  }), key)).toEqual({ local: false, session: true })
})

test('authenticated requests carry the expected account token', async ({ page }) => {
  await seedSession(page)

  const request = page.waitForRequest(req =>
    req.url().includes('/api/') &&
    Boolean(req.headers()['authorization'])
  )

  await page.goto('/app')

  const observed = await request

  expect(observed.headers()['authorization'] ===
    `Bearer ${session().access_token}`).toBe(true)
})

test('invalidated session redirects to authentication', async ({ page }) => {
  await seedSession(page)

  await page.goto('/app')
  await expect(page).toHaveURL(/\/app(?:[/?#]|$)/)

  await page.evaluate(key => {
    localStorage.removeItem(key)
    sessionStorage.removeItem(key)
    window.dispatchEvent(new Event('matchpoint:session-expired'))
  }, key)

  await expect(page).toHaveURL(/\/auth(?:[/?#]|$)/)
})

test('profile editing saves preferences and manages skills through the API contract', async ({ page }) => {
  await seedSession(page, true, 'profile-user')
  let profile = {
    user_id: 'profile-user',
    full_name: 'Profile User',
    experience_level: null,
    preferred_location: null,
    education_level: null,
    about_me: null,
    linkedin_url: null,
    portfolio_url: null,
    preferred_work_modes: [] as string[],
    preferred_employment_types: [] as string[],
    preferred_opportunity_types: [] as string[],
    career_interests: [] as string[],
    target_roles: [] as string[],
    preferred_category_keys: [] as string[],
    skills: [] as { skill_key: string; skill_name: string; proficiency_level: string | null; added_at: string }[],
    updated_at: '2026-12-09T00:00:00Z'
  }
  let savedProfile: Record<string, unknown> | null = null
  const skills: typeof profile.skills = []

  await page.route('**/api/v1/users/me/profile', async route => {
    if (route.request().method() === 'PATCH') {
      savedProfile = route.request().postDataJSON()
      const update = savedProfile as Record<string, unknown>
      profile = {
        ...profile,
        full_name: String(update.full_name),
        experience_level: update.experience_level as string | null,
        preferred_work_modes: update.preferred_work_modes as string[],
        career_interests: update.career_interests as string[],
        target_roles: update.target_roles as string[],
        preferred_category_keys: update.preferred_category_keys as string[],
      }
    }
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ success: true, data: profile, error: null }) })
  })
  let observedSkillPost: unknown = null
  let observedSkillDelete: string | null = null

  await page.route(url =>
    url.hostname === '127.0.0.1' &&
    (
      url.pathname === '/api/v1/users/me/skills' ||
      url.pathname.startsWith('/api/v1/users/me/skills/')
    ), async route => {
    const request = route.request()
    const pathname = new URL(request.url()).pathname
    const method = request.method()

    let status = 200
    let data: unknown = null

    if (method === 'GET' && pathname === '/api/v1/users/me/skills') {
      data = skills
    } else if (method === 'POST' && pathname === '/api/v1/users/me/skills') {
      const body = request.postDataJSON() as {
        skill_key_or_name: string
        proficiency_level: string
      }

      observedSkillPost = body

      const added = {
        skill_key: body.skill_key_or_name,
        skill_name: 'React',
        proficiency_level: body.proficiency_level,
        added_at: '2026-12-09T00:00:00Z'
      }

      skills.push(added)
      status = 201
      data = added
    } else if (method === 'DELETE' && pathname === '/api/v1/users/me/skills/react') {
      observedSkillDelete = pathname
      skills.splice(0, skills.length)
      data = { message: 'Skill removed.' }
    } else {
      await route.fulfill({
        status: 404,
        contentType: 'application/json',
        body: JSON.stringify({
          success: false,
          data: null,
          error: {
            code: 'UNEXPECTED_TEST_REQUEST',
            message: 'Unexpected skill request'
          }
        })
      })
      return
    }

    await route.fulfill({
      status,
      contentType: 'application/json',
      body: JSON.stringify({ success: true, data, error: null })
    })
  })
  await page.route('**/api/v1/categories?*', route => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ success: true, data: [{ category_key: 'software_engineering', category_name: 'Software engineering', canonical_opportunity_count: 12, active_opportunity_count: 8 }], error: null })
  }))
  await page.route('**/api/v1/skills?*', route => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ success: true, data: [{ skill_key: 'react', skill_name: 'React', skill_group: 'Frontend', canonical_opportunity_count: 5, active_opportunity_count: 3 }], error: null })
  }))

  await page.goto('/app/profile')
  await page.getByLabel('Full name').fill('Taylor Example')
  await page.getByLabel('Experience level').selectOption('junior')
  await page.getByRole('button', { name: 'Remote' }).click()
  await page.getByRole('button', { name: 'Software engineering' }).click()
  await page.getByLabel('Career interests').fill('Developer tools, Accessibility')
  await page.getByLabel('Target roles').fill('Frontend Engineer')
  await page.getByRole('button', { name: 'Save profile' }).click()

  await expect.poll(() => savedProfile).toMatchObject({
    full_name: 'Taylor Example',
    experience_level: 'junior',
    preferred_work_modes: ['remote'],
    preferred_category_keys: ['software_engineering'],
    career_interests: ['Developer tools', 'Accessibility'],
    target_roles: ['Frontend Engineer']
  })
  await expect(page.getByText('Profile saved. Your recommendations will use these preferences.')).toBeVisible()

  await page.getByLabel('Find a skill').fill('React')
  await page.getByRole('button', { name: 'Add' }).click()
  await expect(page.getByText('Skill added to your profile.', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Remove React' })).toBeVisible()
  await page.getByRole('button', { name: 'Remove React' }).click()
  await expect(page.getByText('Skill removed.', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Remove React' })).toHaveCount(0)
  expect(observedSkillPost).toMatchObject({
    skill_key_or_name: 'react',
    proficiency_level: 'intermediate'
  })
  expect(observedSkillDelete).toBe('/api/v1/users/me/skills/react')
  expect(skills).toHaveLength(0)
})


test('legacy opportunities route redirects to explore', async ({ page }) => {
  await seedSession(page, true, 'legacy-route-user')
  await page.route('**/api/**', route => route.fulfill({
    status: 503,
    contentType: 'application/json',
    body: JSON.stringify({
      success: false,
      data: null,
      error: { code: 'TEST_UNAVAILABLE', message: 'Test fixture unavailable' }
    })
  }))
  await page.goto('/app/opportunities')
  await expect(page).toHaveURL(/\/app\/explore$/)
})
