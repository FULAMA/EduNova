import { apiRequest } from '../../shared/api/client'

export type DirectionCopilotData = {
  generated_at: string
  analysis_mode: 'DETERMINISTIC' | 'AI_AGGREGATE'
  data_scope: 'AGGREGATED_ONLY'
  external_ai_consent_enabled: boolean
  human_approval_required: boolean
  summary: string
  metrics: {
    active_students: number
    active_enrollments: number
    enrollments_last_30_days: number
    enrollments_total: number
    active_class_assignments: number
    staff_memberships_by_role: Record<string, number>
    staff_profiles_total: number
    staff_profiles_active: number
    pending_leave_requests: number
    pending_invitations: number
    expired_pending_invitations: number
    pending_document_requests: number
    approved_document_requests_waiting_issue: number
    financial: {
      expected: Record<string, string>; collected: Record<string, string>
      outstanding: Record<string, string>; recovery_rate_percent: Record<string, string | null>
    }
    overdue_charges_by_currency: Record<string, { charge_count: number; outstanding: string }>
    overpaid_open_charges_count: number
    as_of: string
  }
  alerts: Array<{ key: string; severity: 'INFO' | 'WARNING' | 'CRITICAL'; title: string; description: string; evidence_key: string }>
  recommendations: Array<{ metric_key: string; evidence: unknown; action: string; source: string }>
  limitations: string[]
}
export const getDirectionCopilotSummary = () =>
  apiRequest<DirectionCopilotData>('/direction/copilot/summary', { authenticated: true })
