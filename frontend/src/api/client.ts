// The single REST boundary — no scattered fetch. A failed request THROWS
// ApiError; it never returns an empty value that could read as "no data".

import type {
  Asset,
  Costs,
  DecisionAction,
  DiagnoseResult,
  DraftDetail,
  DraftSummary,
  Telemetry,
} from './types'

export class ApiError extends Error {
  readonly status: number
  readonly detail: string

  constructor(status: number, detail: string) {
    super(`API ${status}: ${detail}`)
    this.status = status
    this.detail = detail
  }
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(path, init)
  if (!resp.ok) {
    let detail = resp.statusText
    try {
      const body: unknown = await resp.json()
      if (body && typeof body === 'object' && 'detail' in body) {
        detail = String((body as { detail: unknown }).detail)
      }
    } catch {
      // body was not JSON; keep statusText
    }
    throw new ApiError(resp.status, detail)
  }
  return (await resp.json()) as T
}

export function fetchAssets(): Promise<Asset[]> {
  return request<Asset[]>('/api/assets')
}

export function fetchTelemetry(assetId: string): Promise<Telemetry> {
  return request<Telemetry>(`/api/assets/${encodeURIComponent(assetId)}/telemetry`)
}

export function diagnose(assetId: string): Promise<DiagnoseResult> {
  return request<DiagnoseResult>(`/api/assets/${encodeURIComponent(assetId)}/diagnose`, {
    method: 'POST',
  })
}

export function fetchDrafts(status?: string): Promise<DraftSummary[]> {
  const query = status ? `?status=${encodeURIComponent(status)}` : ''
  return request<DraftSummary[]>(`/api/drafts${query}`)
}

export function fetchDraft(draftId: string): Promise<DraftDetail> {
  return request<DraftDetail>(`/api/drafts/${encodeURIComponent(draftId)}`)
}

export function decide(
  draftId: string,
  action: DecisionAction,
  actor: string,
): Promise<{ draft_id: string; status: string }> {
  return request(`/api/drafts/${encodeURIComponent(draftId)}/decision`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action, actor }),
  })
}

export function fetchCosts(): Promise<Costs> {
  return request<Costs>('/api/costs')
}
