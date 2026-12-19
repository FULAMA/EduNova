import { apiRequest } from '../../shared/api/client'

export type HRProfile = {
  id: string; user_id: string; email: string; first_name: string; last_name: string
  professional_phone: string | null; staff_code: string | null; position: string
  department: string | null; hire_date: string | null; employment_status: string
}
export type HRInvitation = { id: string; email: string; role: string; status: string; expires_at: string }
export type HRLeave = { id: string; staff_profile_id: string; leave_type: string; start_date: string; end_date: string; status: string; reason: string | null; decision_reason: string | null }
export type HRContract = { id: string; contract_type: string; reference: string | null; start_date: string; end_date: string | null; status: string; notes: string | null }
export type HRAssignment = { id: string; assignment_type: string; label: string; start_date: string; end_date: string | null; status: string }

export const listHRProfiles = () => apiRequest<HRProfile[]>('/hr/staff', { authenticated: true })
export const saveHRProfile = (userId: string, data: Record<string, unknown>) =>
  apiRequest<HRProfile>(`/hr/staff/${userId}/profile`, { method: 'PUT', body: JSON.stringify(data), authenticated: true })
export const listHRInvitations = () => apiRequest<HRInvitation[]>('/hr/invitations', { authenticated: true })
export const createHRInvitation = (data: { email: string; role: string; expires_in_hours: number }) =>
  apiRequest<HRInvitation & { token: string; delivery: string }>('/hr/invitations', { method: 'POST', body: JSON.stringify(data), authenticated: true })
export const revokeHRInvitation = (id: string) =>
  apiRequest<{ status: string }>(`/hr/invitations/${id}/revoke`, { method: 'POST', authenticated: true })
export const listHRLeaves = () => apiRequest<HRLeave[]>('/hr/leave-requests', { authenticated: true })
export const decideHRLeave = (id: string, decision: string, reason?: string) =>
  apiRequest<HRLeave>(`/hr/leave-requests/${id}/decision`, { method: 'POST', body: JSON.stringify({ decision, reason }), authenticated: true })
export const listHRContracts = (profileId: string) =>
  apiRequest<HRContract[]>(`/hr/staff/${profileId}/contracts`, { authenticated: true })
export const listHRAssignments = (profileId: string) =>
  apiRequest<HRAssignment[]>(`/hr/staff/${profileId}/assignments`, { authenticated: true })
export const createHRContract = (profileId: string, data: Record<string, unknown>) =>
  apiRequest(`/hr/staff/${profileId}/contracts`, { method: 'POST', body: JSON.stringify(data), authenticated: true })
export const createHRAssignment = (profileId: string, data: Record<string, unknown>) =>
  apiRequest(`/hr/staff/${profileId}/assignments`, { method: 'POST', body: JSON.stringify(data), authenticated: true })
