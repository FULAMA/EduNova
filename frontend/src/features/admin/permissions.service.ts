import { apiRequest } from '../../shared/api/client'

export type PermissionItem = { permission_key: string; allowed: boolean }
export type PermissionDelegation = {
  id: string; grantor_user_id: string; grantee_user_id: string; permission_key: string
  reason: string; created_at: string; expires_at: string; revoked_at: string | null
}
export const getPermissionCatalog = () => apiRequest<Array<{ permission_key: string }>>('/permissions/catalog')
export const getMyPermissions = () => apiRequest<PermissionItem[]>('/permissions/me', { authenticated: true })
export const listPermissionDelegations = () => apiRequest<PermissionDelegation[]>('/permissions/delegations', { authenticated: true })
export const createPermissionDelegation = (data: { grantee_user_id: string; permission_key: string; reason: string; expires_in_days: number }) =>
  apiRequest<PermissionDelegation>('/permissions/delegations', { method: 'POST', body: JSON.stringify(data), authenticated: true })
export const revokePermissionDelegation = (id: string) =>
  apiRequest<{ status: string }>(`/permissions/delegations/${id}/revoke`, { method: 'POST', authenticated: true })
export const setPermissionOverride = (userId: string, data: { permission_key: string; effect: 'ALLOW' | 'DENY'; reason: string; expires_in_days?: number }) =>
  apiRequest(`/permissions/members/${userId}/overrides`, { method: 'PUT', body: JSON.stringify(data), authenticated: true })
export const revokePermissionOverride = (userId: string, permissionKey: string) =>
  apiRequest(`/permissions/members/${userId}/overrides/${permissionKey}`, { method: 'DELETE', authenticated: true })
