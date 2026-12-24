import { apiRequest } from '../../shared/api/client'

export type StaffMember = {
  membership_id: string
  user_id: string
  tenant_id: string
  role: 'ADMIN' | 'DIRECTION' | 'PROF' | 'ACCOUNTANT' | 'CASHIER' | 'SECRETARIAT'
  membership_status: 'PENDING' | 'ACTIVE' | 'SUSPENDED' | 'REVOKED'
  email: string
  account_status: 'PENDING' | 'ACTIVE' | 'SUSPENDED' | 'DEACTIVATED'
  account_active: boolean
  two_factor_enabled: boolean
}

export type StaffDirectoryFilters = {
  role?: StaffMember['role'] | ''
  status?: StaffMember['membership_status'] | ''
  search?: string
  limit?: number
  offset?: number
}

export function listStaffDirectory(filters: StaffDirectoryFilters = {}): Promise<StaffMember[]> {
  const params = new URLSearchParams()
  if (filters.role) params.set('role', filters.role)
  if (filters.status) params.set('status', filters.status)
  if (filters.search?.trim()) params.set('search', filters.search.trim())
  params.set('limit', String(filters.limit ?? 25))
  params.set('offset', String(filters.offset ?? 0))
  return apiRequest(`/memberships/staff?${params.toString()}`, { authenticated: true })
}
