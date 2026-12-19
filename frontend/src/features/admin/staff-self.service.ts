import { apiRequest } from '../../shared/api/client'

export type MyHRProfile = { id: string; first_name: string; last_name: string; position: string; staff_code: string | null }
export type MyLeaveRequest = { id: string; leave_type: string; start_date: string; end_date: string; reason: string | null; status: string; decision_reason: string | null }
export const getMyHRProfile = () => apiRequest<MyHRProfile>('/hr/me/profile', { authenticated: true })
export const listMyHRLeaves = () => apiRequest<MyLeaveRequest[]>('/hr/me/leave-requests', { authenticated: true })
export const submitMyHRLeave = (data: { leave_type: string; start_date: string; end_date: string; reason?: string }) =>
  apiRequest<MyLeaveRequest>('/hr/me/leave-requests', { method: 'POST', body: JSON.stringify(data), authenticated: true })
