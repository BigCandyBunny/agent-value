// App-005 REST surface, on the shared request helper.

import { request } from './client'

export interface Transcript {
  transcript_id: string
  operator: string
  title: string
  interview_date: string
  spans: number
}

export interface KnowledgeEntry {
  entry_id: string
  asset_id: string
  title: string
  summary: string
  span_refs: string[]
}

export interface QASource {
  ref: string
  resolved: string | null
}

export interface QAResponse {
  kind: 'answered' | 'gap'
  answer: string | null
  span_refs: string[]
  sources: QASource[]
  gap_id: number | null
  calls: number
  total_cost_nok: string
}

export interface QAExchange {
  id: number
  question: string
  kind: 'answered' | 'gap'
  answer: string | null
  span_refs: string[]
  created_at: string
}

export interface Gap {
  gap_id: number
  question: string
  asset_id: string | null
  status: string
  created_at: string
}

export function fetchTranscripts(): Promise<Transcript[]> {
  return request<Transcript[]>('/api/knowledge/transcripts')
}

export function ingestTranscript(
  transcriptId: string,
): Promise<{ draft_id: string; calls: number; total_cost_nok: string }> {
  return request(`/api/knowledge/transcripts/${encodeURIComponent(transcriptId)}/ingest`, {
    method: 'POST',
  })
}

export function fetchEntries(assetId?: string): Promise<KnowledgeEntry[]> {
  const query = assetId ? `?asset_id=${encodeURIComponent(assetId)}` : ''
  return request<KnowledgeEntry[]>(`/api/knowledge/entries${query}`)
}

export function askQuestion(question: string): Promise<QAResponse> {
  return request<QAResponse>('/api/qa', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  })
}

export function fetchGaps(): Promise<Gap[]> {
  return request<Gap[]>('/api/gaps')
}

export function resolveRef(ref: string): Promise<{ ref: string; resolved: string }> {
  return request<{ ref: string; resolved: string }>(
    `/api/resolve?ref=${encodeURIComponent(ref)}`,
  )
}
