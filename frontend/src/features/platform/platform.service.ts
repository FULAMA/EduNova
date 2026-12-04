import { apiRequest } from "../../shared/api/client"

export interface TenantUsage {
  tenant_id: string
  tenant_name: string
  plan: string
  status: string
  student_count: number
  user_count: number
  price_cents: number
  currency: string
}

export interface PlatformDashboard {
  total_tenants: number
  active_tenants: number
  suspended_tenants: number
  total_students: number
  total_revenue_cents: number
  tenants: TenantUsage[]
}

export async function fetchPlatformDashboard(): Promise<PlatformDashboard> {
  return apiRequest<PlatformDashboard>("/platform/dashboard", { authenticated: true })
}

export async function suspendTenant(tenantId: string): Promise<void> {
  await apiRequest<unknown>(`/platform/tenants/${encodeURIComponent(tenantId)}/suspend`, { method: "POST", authenticated: true })
}

export async function activateTenant(tenantId: string): Promise<void> {
  await apiRequest<unknown>(`/platform/tenants/${encodeURIComponent(tenantId)}/activate`, { method: "POST", authenticated: true })
}

export type CreateTenantPayload = {
  school_name: string
  admin_name: string
  email: string
  password: string
}

export type CreatedTenant = {
  tenant_id: string
  tenant_name: string
  tenant_slug: string
  user_id: string
  admin_name: string
  email: string
  role: string
}

export async function createTenant(payload: CreateTenantPayload): Promise<CreatedTenant> {
  return apiRequest<CreatedTenant>("/platform/tenants", {
    method: "POST",
    authenticated: true,
    body: JSON.stringify(payload),
  })
}
