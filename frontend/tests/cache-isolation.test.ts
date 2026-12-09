import { describe, expect, it } from 'vitest'
import { QueryClient } from '@tanstack/react-query'

function createClient() {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false }
    }
  })
}

describe('Account cache isolation', () => {
  it('removes private account data on session transition', () => {
    const client = createClient()

    client.setQueryData(['career-profile'], { owner: 'a' })
    client.setQueryData(['saved-opportunities'], [{ owner: 'a' }])
    client.setQueryData(['recommendations'], [{ owner: 'a' }])
    client.setQueryData(['profile-skills'], ['private-skill'])

    void client.cancelQueries()
    client.clear()

    expect(client.getQueryCache().getAll()).toHaveLength(0)
    expect(client.getQueryData(['career-profile'])).toBeUndefined()
    expect(client.getQueryData(['saved-opportunities'])).toBeUndefined()
    expect(client.getQueryData(['recommendations'])).toBeUndefined()
    expect(client.getQueryData(['profile-skills'])).toBeUndefined()
  })

  it('prevents pending old-account queries from restoring cleared data', async () => {
    const client = createClient()

    let resolve!: (value: { owner: string }) => void

    const pending = new Promise<{ owner: string }>(done => {
      resolve = done
    })

    const request = client.fetchQuery({
      queryKey: ['career-profile'],
      queryFn: () => pending
    }).catch(() => undefined)

    void client.cancelQueries()
    client.clear()

    resolve({ owner: 'a' })
    await request

    expect(client.getQueryData(['career-profile'])).toBeUndefined()
  })

  it('preserves new-account data after old-account query completion', async () => {
    const client = createClient()

    let resolve!: (value: { owner: string }) => void

    const pending = new Promise<{ owner: string }>(done => {
      resolve = done
    })

    const request = client.fetchQuery({
      queryKey: ['career-profile'],
      queryFn: () => pending
    }).catch(() => undefined)

    void client.cancelQueries()
    client.clear()

    client.setQueryData(['career-profile'], { owner: 'b' })

    resolve({ owner: 'a' })
    await request

    expect(client.getQueryData(['career-profile']))
      .toEqual({ owner: 'b' })
  })

  it('clears mutation state during session transition', () => {
    const client = createClient()

    client.getMutationCache().build(client, {
      mutationFn: async () => ({ owner: 'a' })
    })

    expect(client.getMutationCache().getAll()).toHaveLength(1)

    client.clear()

    expect(client.getMutationCache().getAll()).toHaveLength(0)
  })
})