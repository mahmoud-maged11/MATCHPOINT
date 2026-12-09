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