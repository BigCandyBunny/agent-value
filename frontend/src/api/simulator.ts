// App-003 REST surface, on the shared request helper.

import { request } from './client'

export interface Stats {
  mean: number
  p5: number
  p50: number
  p95: number
}

export interface SimulationResult {
  baseline: Stats
  shocked: Stats
  delta_mean: number
  prob_negative_shocked: number
  tornado: Record<string, number>
  per_plant_delta_mean: Record<string, number>
  n_paths: number
  seed: number
  horizon_quarters: number
}

export interface SimulateResponse {
  kind: 'simulation' | 'clarification'
  total_cost_nok: string
  calls: number
  simulation_id?: number
  result?: SimulationResult
  narration?: string
  clarification_question?: string
}

export interface Plant {
  plant_id: string
  name: string
  quarterly_volume_units: number
  hedged_share: number
}

export function fetchPlants(): Promise<Plant[]> {
  return request<Plant[]>('/api/plants')
}

export function simulate(query: string): Promise<SimulateResponse> {
  return request<SimulateResponse>('/api/simulate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query }),
  })
}
