import { test, expect, type Page } from '@playwright/test'
import { randomUUID } from 'node:crypto'

const api = 'http://127.0.0.1:8089'
const key = 'matchpoint.auth.session'

test.beforeEach(() => {
  if (process.env.MP_LIVE_ISOLATION_VERIFIED !== '1') {
    throw new Error('Isolated runtime authorization required')
  }
})

function account(prefix: string) {
  const id = randomUUID().replaceAll('-', '')

  return {
    email: `${prefix}_${id}@matchpoint.dev`,
    password: `Mp9!${id}`,
    name: `${prefix} ${id.slice(0, 12)}`
  }
}

async function register(page: Page, user: ReturnType<typeof account>) {
  await page.goto('/auth/register')
  await page.locator('#fullName').fill(user.name)
  await page.locator('#email').fill(user.email)
  await page.locator('#password').fill(user.password)

  const response = page.waitForResponse(r =>
    r.url() === `${api}/api/v1/auth/register` &&
    r.request().method() === 'POST'
  )

  await page.getByRole('button', {
    name: 'Create my account'
  }).click()

  expect((await response).status()).toBe(201)
  await expect(page).toHaveURL(/\/app(?:[/?#]|$)/)
}

async function readSession(page: Page) {
  return page.evaluate(key => {
    return JSON.parse(localStorage.getItem(key) ?? 'null')
  }, key)
}

async function verifyProfile(page: Page, name: string) {
  await expect(page.locator('input[name="fullName"]'))
    .toHaveValue(name, { timeout: 20000 })
}

test('live automatic token refresh and retry', async ({ page }) => {
  const user = account('Refresh')

  await register(page, user)
  console.log('LIVE_CHECK=REFRESH_ACCOUNT_CREATED')

  const previous = await readSession(page)

  expect(Boolean(previous?.refresh_token)).toBe(true)

  await page.evaluate(key => {
    const session = JSON.parse(localStorage.getItem(key)!)

    const parts = session.access_token.split('.')

    if (parts.length !== 3) {
      throw new Error('Unexpected token format')
    }

    parts[2] =
      (parts[2][0] === 'A' ? 'B' : 'A') + parts[2].slice(1)

    session.access_token = parts.join('.')

    localStorage.setItem(key, JSON.stringify(session))
  }, key)

  const events: string[] = []

  page.on('response', response => {
    const url = new URL(response.url())

    if (url.origin !== api) return

    if (url.pathname === '/api/v1/auth/refresh' &&
        response.request().method() === 'POST') {
      events.push(`refresh:${response.status()}`)
    }

    if (url.pathname === '/api/v1/users/me/profile') {
      events.push(`profile:${response.status()}`)
    }

    if (response.status() === 401) {
      events.push('unauthorized')
    }
  })

  await page.goto('/app/profile')

  await expect.poll(() =>
    events.includes('unauthorized')
  ).toBe(true)

  console.log('LIVE_CHECK=REAL_UNAUTHORIZED_RECEIVED')

  await expect.poll(() =>
    events.includes('refresh:200')
  ).toBe(true)

  console.log('LIVE_CHECK=REAL_REFRESH_HTTP_200')

  await expect.poll(() =>
    events.includes('profile:200')
  ).toBe(true)

  await verifyProfile(page, user.name)

  const current = await readSession(page)

  expect(current.user.id === previous.user.id).toBe(true)

  expect(
    current.refresh_token !== previous.refresh_token
  ).toBe(true)

  expect(Boolean(current.access_token)).toBe(true)

  expect(
    events.filter(event => event.startsWith('refresh:')).length
  ).toBe(1)

  console.log('LIVE_CHECK=REFRESH_TOKEN_ROTATED')
  console.log('LIVE_CHECK=SINGLE_FLIGHT_REFRESH')
  console.log('LIVE_CHECK=AUTHORIZED_RETRY_SUCCEEDED')
  console.log('LIVE_CHECK=REFRESH_ACCEPTANCE_PASSED')
})

test('live profile cache isolation across accounts', async ({ page, browser }) => {
  const first = account('Alpha')
  const second = account('Beta')

  await register(page, first)

  await page.goto('/app/profile')
  await verifyProfile(page, first.name)

  console.log('LIVE_CHECK=ACCOUNT_A_PROFILE_LOADED')

  const original = await readSession(page)

  const independent = await browser.newContext({
    baseURL: 'http://127.0.0.1:4179'
  })

  try {
    const secondPage = await independent.newPage()

    await register(secondPage, second)

    await secondPage.goto('/app/profile')
    await verifyProfile(secondPage, second.name)

    const replacement = await readSession(secondPage)

    expect(original.user.id !== replacement.user.id).toBe(true)

    console.log('LIVE_CHECK=ACCOUNT_B_PROFILE_LOADED')

    const sibling = await page.context().newPage()

    await sibling.goto('/app/profile')

    const documentMarker = randomUUID()

    await page.evaluate(marker => {
      document.documentElement.dataset.testDocument = marker
    }, documentMarker)

    const response = page.waitForResponse(r =>
      r.url() === `${api}/api/v1/users/me/profile` &&
      r.status() === 200 &&
      r.request().headers()['authorization'] ===
        `Bearer ${replacement.access_token}`
    )

    // Transfer a genuine authenticated session through another
    // same-origin tab, producing a real browser storage event.
    await sibling.evaluate(({ key, session }) => {
      localStorage.setItem(key, JSON.stringify(session))
    }, { key, session: replacement })

    const profileResponse = await response
    const payload = await profileResponse.json()

    expect(
      payload.data?.user_id === replacement.user.id
    ).toBe(true)

    await verifyProfile(page, second.name)

    expect(
      await page.locator('input[name="fullName"]').inputValue()
      === first.name
    ).toBe(false)

    expect(await page.evaluate(marker =>
      document.documentElement.dataset.testDocument === marker,
      documentMarker
    )).toBe(true)

    console.log('LIVE_CHECK=ACCOUNT_SWITCH_WITHOUT_RELOAD')
    console.log('LIVE_CHECK=ACCOUNT_B_REAL_PROFILE_RESPONSE')
    console.log('LIVE_CHECK=ACCOUNT_A_PROFILE_NOT_RETAINED')
    console.log('LIVE_CHECK=CACHE_ISOLATION_ACCEPTANCE_PASSED')

    await sibling.close()
  } finally {
    await independent.close()
  }
})