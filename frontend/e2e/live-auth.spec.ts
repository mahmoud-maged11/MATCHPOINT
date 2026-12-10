import { test, expect, type Page } from '@playwright/test'
import { randomUUID } from 'node:crypto'

const api = process.env.MP_LIVE_API_URL ?? 'http://127.0.0.1:8089'
const key = 'matchpoint.auth.session'

async function register(page: Page, email: string, password: string, name: string) {
  await page.goto('/auth/register')
  await page.locator('#fullName').fill(name)
  await page.locator('#email').fill(email)
  await page.locator('#password').fill(password)

  const response = page.waitForResponse(r =>
    r.url() === `${api}/api/v1/auth/register` &&
    r.request().method() === 'POST'
  )

  await page.getByRole('button', { name: 'Create my account' }).click()

  expect((await response).status()).toBe(201)
  await expect(page).toHaveURL(/\/app(?:[/?#]|$)/)
}

async function login(page: Page, email: string, password: string, remember: boolean) {
  await page.goto('/auth')
  await page.locator('#email').fill(email)
  await page.locator('#password').fill(password)
  const checkbox = page.getByRole('checkbox')

  if ((await checkbox.isChecked()) !== remember) {
    await page.getByText('Keep me signed in', { exact: true }).click()
  }

  if (remember) {
    await expect(checkbox).toBeChecked()
  } else {
    await expect(checkbox).not.toBeChecked()
  }

  const response = page.waitForResponse(r =>
    r.url() === `${api}/api/v1/auth/login` &&
    r.request().method() === 'POST'
  )

  await page.getByRole('button', { name: 'Sign in to MATCHPOINT' }).click()

  expect((await response).status()).toBe(200)
  await expect(page).toHaveURL(/\/app(?:[/?#]|$)/)
}

async function verifyIdentity(page: Page, email: string) {
  const valid = await page.evaluate(async ({ key, api, email }) => {
    const session = JSON.parse(
      localStorage.getItem(key) ??
      sessionStorage.getItem(key) ??
      'null'
    )

    if (!session?.access_token) return false

    const response = await fetch(`${api}/api/v1/users/me`, {
      headers: {
        Authorization: `Bearer ${session.access_token}`
      }
    })

    if (response.status !== 200) return false

    const result = await response.json()
    return result.data?.email === email
  }, { key, api, email })

  expect(valid).toBe(true)
}

async function logout(page: Page) {
  const response = page.waitForResponse(r =>
    r.url() === `${api}/api/v1/auth/logout` &&
    r.request().method() === 'POST'
  )

  await page.getByRole('button', {
    name: /sign out|log out|logout/i
  }).first().click()

  expect((await response).status()).toBe(200)
  await expect(page).toHaveURL(/\/auth(?:[/?#]|$)/)

  expect(await page.evaluate(key =>
    !localStorage.getItem(key) &&
    !sessionStorage.getItem(key), key
  )).toBe(true)
}

test('live browser authentication and account isolation', async ({ page }) => {
  const id = randomUUID().replaceAll('-', '')
  const emailA = `ws07a_${id}@matchpoint.dev`
  const emailB = `ws07b_${id}@matchpoint.dev`
  const password = `Mp9!${id}`

  await test.step('Anonymous route protection', async () => {
    console.log('LIVE_STEP_STARTED=Anonymous route protection')
    await page.goto('/app/profile')
    await expect(page).toHaveURL(/\/auth(?:[/?#]|$)/)
  })

  await test.step('Real account A registration', async () => {
    console.log('LIVE_STEP_STARTED=Real account A registration')
    await register(page, emailA, password, 'Browser Alpha')
    await verifyIdentity(page, emailA)
  })

  await test.step('Remembered session survives reload', async () => {
    console.log('LIVE_STEP_STARTED=Remembered session survives reload')
    await page.reload()
    await expect(page).toHaveURL(/\/app(?:[/?#]|$)/)
    await verifyIdentity(page, emailA)

    expect(await page.evaluate(key =>
      Boolean(localStorage.getItem(key)), key
    )).toBe(true)
  })

  await test.step('Real logout clears session', async () => {
    console.log('LIVE_STEP_STARTED=Real logout clears session')
    await logout(page)
    await page.goto('/app')
    await expect(page).toHaveURL(/\/auth(?:[/?#]|$)/)
  })

  await test.step('Real session-only login', async () => {
    console.log('LIVE_STEP_STARTED=Real session-only login')
    await login(page, emailA, password, false)
    await verifyIdentity(page, emailA)

    expect(await page.evaluate(key => ({
      local: Boolean(localStorage.getItem(key)),
      session: Boolean(sessionStorage.getItem(key))
    }), key)).toEqual({ local: false, session: true })

    await page.reload()
    await verifyIdentity(page, emailA)
    await logout(page)
  })

  await test.step('Real account B and identity isolation', async () => {
    console.log('LIVE_STEP_STARTED=Real account B and identity isolation')
    await register(page, emailB, password, 'Browser Beta')
    await verifyIdentity(page, emailB)
    await logout(page)
  })

  await test.step('Account A remains independently accessible', async () => {
    console.log('LIVE_STEP_STARTED=Account A remains independently accessible')
    await login(page, emailA, password, true)
    await verifyIdentity(page, emailA)
    await logout(page)
  })
})

test.beforeEach(() => {
  if (process.env.MP_LIVE_ISOLATION_VERIFIED !== '1') {
    throw new Error('Isolated runtime authorization required')
  }
})
