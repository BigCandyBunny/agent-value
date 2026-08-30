// App-002 REST surface, on the shared request helper. A failed request
// throws ApiError — never an empty value that could read as "no data".

import { request } from './client'
import type { DraftStatus, Provenance } from './types'

export type ShortageStatus = 'open' | 'sourcing' | 'resolved'

export interface Shortage {
  shortage_id: string
  commodity: string
  quantity: number
  needed_by_days: number
  status: ShortageStatus
}

export interface GateVerdict {
  passed: boolean
  reasons: string[]
}

export interface OutreachEmail {
  subject: string
  body: string
}

export interface Bid {
  supplier_id: string
  offered_unit_price_nok: number
  lead_time_days: number
  outreach_email: OutreachEmail
  rationale: string
  gate_verdict: GateVerdict
}

export interface SourcingPayload {
  shortage_id: string
  commodity: string
  quantity: number
  needed_by_days: number
  bids: Bid[]
  selected_supplier_id: string | null
}

export interface SourcingDraft {
  draft_id: string
  subject_id: string
  status: DraftStatus
  created_at: string
  payload: SourcingPayload
  provenance: Provenance
  cost_nok: string
}

export interface SourceResult {
  draft_id: string
  calls: number
  total_cost_nok: string
  selected_supplier_id: string | null
}

export function fetchShortages(): Promise<Shortage[]> {
  return request<Shortage[]>('/api/shortages')
}

export function sourceShortage(shortageId: string): Promise<SourceResult> {
  return request<SourceResult>(`/api/shortages/${encodeURIComponent(shortageId)}/source`, {
    method: 'POST',
  })
}

export function fetchSourcingDraft(draftId: string): Promise<SourcingDraft> {
  return request<SourcingDraft>(`/api/drafts/${encodeURIComponent(draftId)}`)
}
