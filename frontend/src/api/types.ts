// Mirrors the FastAPI response shapes in apps/m001_maintenance/api.py.

export type AssetStatus = 'ok' | 'alert' | 'no-data'
export type DraftStatus = 'pending' | 'approved' | 'rejected'
export type DecisionAction = 'approved' | 'rejected'

export interface Asset {
  asset_id: string
  baseline_vib_rms: number
  baseline_temp_c: number
  fault: string
  latest_vib_rms: number | null
  latest_temp_c: number | null
  status: AssetStatus
}

export interface Telemetry {
  hours: number[]
  vib_rms: number[]
  temp_c: number[]
}

export interface DiagnoseResult {
  draft_id: string
  calls: number
  total_cost_nok: string
}

export interface ManualRef {
  doc_id: string
  section: string
}

export interface RepairStep {
  step: string
  manual_ref: ManualRef
}

export interface Part {
  part_no: string
  quantity: number
}

export interface WorkOrderPayload {
  asset_id: string
  root_cause_hypothesis: string
  repair_steps: RepairStep[]
  parts: Part[]
  telemetry_window: { asset_id: string; start_hour: number; end_hour: number }
  confidence: number
}

export interface ToolEvent {
  name: string
  tool_input: Record<string, unknown>
  output: string
}

export interface Provenance {
  system_prompt: string
  user_prompt: string
  tool_events: ToolEvent[]
}

export interface DraftSummary {
  draft_id: string
  subject_id: string
  status: DraftStatus
  created_at: string
}

export interface DraftDetail extends DraftSummary {
  payload: WorkOrderPayload
  provenance: Provenance
  cost_nok: string
}

export interface Costs {
  calls: number
  total_nok: string
}
