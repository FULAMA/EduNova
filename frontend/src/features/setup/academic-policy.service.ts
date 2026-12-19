import { apiRequest } from '../../shared/api/client'

export type AcademicPolicyScope = 'SCHOOL' | 'GRADE' | 'ACADEMIC_YEAR'
export type AcademicEvaluationMode = 'NUMERIC' | 'COMPETENCY' | 'HYBRID'
export type AcademicPolicy = {
  id: string
  name: string
  version: number
  scope_type: AcademicPolicyScope
  scope_id: string | null
  status: 'DRAFT' | 'ACTIVE' | 'ARCHIVED'
  evaluation_mode: AcademicEvaluationMode
  grading_scale: number | null
  passing_average: number | null
  minimum_subject_average: number | null
  max_failed_subjects: number | null
  rounding_precision: number
  competency_levels: string[]
  effective_from: string | null
  effective_to: string | null
}
export type AcademicPolicyInput = Omit<AcademicPolicy, 'id' | 'version' | 'status'>

export function listAcademicPolicies(): Promise<AcademicPolicy[]> {
  return apiRequest('/academic-policies', { authenticated: true })
}
export function createAcademicPolicy(data: AcademicPolicyInput): Promise<AcademicPolicy> {
  return apiRequest('/academic-policies', { method: 'POST', authenticated: true, body: JSON.stringify(data) })
}
export function updateAcademicPolicy(id: string, data: AcademicPolicyInput): Promise<AcademicPolicy> {
  return apiRequest(`/academic-policies/${encodeURIComponent(id)}`, {
    method: 'PATCH', authenticated: true, body: JSON.stringify(data),
  })
}
export function activateAcademicPolicy(id: string): Promise<AcademicPolicy> {
  return apiRequest(`/academic-policies/${encodeURIComponent(id)}/activate`, { method: 'POST', authenticated: true })
}
export function archiveAcademicPolicy(id: string): Promise<AcademicPolicy> {
  return apiRequest(`/academic-policies/${encodeURIComponent(id)}/archive`, { method: 'POST', authenticated: true })
}
