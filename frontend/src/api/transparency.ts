// App-004 REST surface, on the shared request helper.

import { request } from './client'
import type { DraftStatus } from './types'

export interface PortfolioSupplier {
  supplier_id: string
  name: string
  country: string
  sector: string
  tier: number
  certifications: string[]
  spend_nok: string
  last_audit: string | null
}

export interface RiskSignal {
  code: string
  reason: string
  weight: number
  source_refs: string[]
}

export interface SupplierRisk {
  supplier_id: string
  name: string
  score: number
  signals: RiskSignal[]
}

export interface ClaimSource {
  ref: string
  resolved: string | null
}

export interface StatementClaim {
  text: string
  source_refs: string[]
  sources: ClaimSource[]
}

export interface StatementSection {
  draft_id: string
  section: 'organisation' | 'risk_findings' | 'measures'
  status: DraftStatus
  title: string
  claims: StatementClaim[]
  created_at: string
}

export interface StatementResponse {
  sections: StatementSection[]
}

export interface DraftStatementResponse {
  draft_ids: string[]
  calls: number
  total_cost_nok: string
}

export function fetchPortfolio(): Promise<PortfolioSupplier[]> {
  return request<PortfolioSupplier[]>('/api/portfolio')
}

export function fetchRisk(): Promise<SupplierRisk[]> {
  return request<SupplierRisk[]>('/api/risk')
}

export function fetchStatement(): Promise<StatementResponse> {
  return request<StatementResponse>('/api/statement')
}

export function draftStatement(): Promise<DraftStatementResponse> {
  return request<DraftStatementResponse>('/api/statement/draft', { method: 'POST' })
}

export function resolveRef(ref: string): Promise<{ ref: string; resolved: string }> {
  return request<{ ref: string; resolved: string }>(
    `/api/resolve?ref=${encodeURIComponent(ref)}`,
  )
}
