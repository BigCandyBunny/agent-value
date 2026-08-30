import { afterEach, describe, expect, it, vi } from 'vitest'

import { ApiError, decide, fetchAssets } from './client'

function mockFetch(status: number, body: unknown): void {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => ({
      ok: status >= 200 && status < 300,
      status,
      statusText: `HTTP ${status}`,
      json: async () => body,
    })),
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('client', () => {
  it('returns parsed JSON on success', async () => {
    mockFetch(200, [{ asset_id: 'P-101' }])
    const assets = await fetchAssets()
    expect(assets[0]?.asset_id).toBe('P-101')
  })

  it('throws ApiError with server detail on non-2xx — never returns empty', async () => {
    mockFetch(409, { detail: 'no sustained breach' })
    await expect(fetchAssets()).rejects.toThrowError(ApiError)
    await expect(fetchAssets()).rejects.toMatchObject({
      status: 409,
      detail: 'no sustained breach',
    })
  })

  it('posts the decision body', async () => {
    mockFetch(200, { draft_id: 'x', status: 'approved' })
    await decide('x', 'approved', 'leif')
    const fetchMock = vi.mocked(fetch)
    const [url, init] = fetchMock.mock.calls[0]!
    expect(url).toBe('/api/drafts/x/decision')
    expect(JSON.parse(String(init?.body))).toEqual({
      action: 'approved',
      actor: 'leif',
    })
  })

  it('propagates network failure as a rejection', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => {
        throw new TypeError('network down')
      }),
    )
    await expect(fetchAssets()).rejects.toThrow('network down')
  })
})
