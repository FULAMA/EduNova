import { apiRequest } from '../../shared/api/client'

export type SecretariatWorkItem = {
  request_id: string; document_type: string; request_status: string; requested_at: string
  purpose: string | null; student_first_name: string; student_last_name: string
  work_item_id: string | null; assigned_to: string | null; assigned_by: string | null
  assigned_at: string | null; due_at: string | null; work_status: 'OPEN' | 'IN_PROGRESS' | 'COMPLETED' | null
  notes: string | null; assigned_email: string | null; assigned_by_email: string | null
}
export type SecretariatNotification = {
  id: string; request_id: string; title: string; body: string; created_at: string; read_at: string | null
}
export const listSecretariatWorkItems = () => apiRequest<SecretariatWorkItem[]>('/secretariat/work-items', { authenticated: true })
export const listMySecretariatWorkItems = () => apiRequest<SecretariatWorkItem[]>('/secretariat/my-work', { authenticated: true })
export const assignSecretariatRequest = (requestId: string, data: { assigned_to: string; due_at?: string; notes?: string }) =>
  apiRequest<SecretariatWorkItem>(`/secretariat/requests/${requestId}/assignment`, { method: 'POST', body: JSON.stringify(data), authenticated: true })
export const updateSecretariatWorkStatus = (requestId: string, status: string, notes?: string) =>
  apiRequest<SecretariatWorkItem>(`/secretariat/requests/${requestId}/status`, { method: 'POST', body: JSON.stringify({ status, notes }), authenticated: true })
export const listSecretariatNotifications = () =>
  apiRequest<SecretariatNotification[]>('/secretariat/notifications?unread_only=false', { authenticated: true })
export const markSecretariatNotificationRead = (id: string) =>
  apiRequest<{ status: string }>(`/secretariat/notifications/${id}/read`, { method: 'POST', authenticated: true })
