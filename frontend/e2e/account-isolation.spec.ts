import { test, expect } from '@playwright/test'

const key = 'matchpoint.auth.session'

function session(user: string) {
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

test('account transition replaces authenticated request identity', async ({ page }) => {
  const first = session('account-a')
  const second = session('account-b')

  await page.addInitScript(({ key, value }) => {
    if (!localStorage.getItem(key)) {
      localStorage.setItem(key, JSON.stringify(value))
    }
  }, { key, value: first })

  const observed: string[] = []

  await page.route('**/*', async route => {
    const url = new URL(route.request().url())

    if (url.hostname !== '127.0.0.1') {
      await route.abort()
      return
    }

    if (url.pathname.startsWith('/api/')) {
      const authorization = route.request().headers()['authorization']

      if (authorization) observed.push(authorization)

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

  await page.goto('/app')

  await expect.poll(() =>
    observed.includes(`Bearer ${first.access_token}`)
  ).toBe(true)

  observed.length = 0

  await page.evaluate(({ key, value }) => {
    const oldValue = localStorage.getItem(key)
    const newValue = JSON.stringify(value)

    localStorage.setItem(key, newValue)

    window.dispatchEvent(new StorageEvent('storage', {
      key,
      oldValue,
      newValue,
      storageArea: localStorage
    }))
  }, { key, value: second })

  await expect.poll(() =>
    observed.includes(`Bearer ${second.access_token}`)
  ).toBe(true)

  expect(observed.includes(`Bearer ${first.access_token}`))
    .toBe(false)

  await expect(page).toHaveURL(/\/app(?:[/?#]|$)/)

  await page.evaluate(key => {
    localStorage.removeItem(key)
    sessionStorage.removeItem(key)
    window.dispatchEvent(new Event('matchpoint:session-expired'))
  }, key)

  await expect(page).toHaveURL(/\/auth(?:[/?#]|$)/)

  expect(await page.evaluate(key =>
    !localStorage.getItem(key) &&
    !sessionStorage.getItem(key), key
  )).toBe(true)
})