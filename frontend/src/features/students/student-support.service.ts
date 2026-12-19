import { apiRequest } from '../../shared/api/client'

export type StudentSupportIntervention = {
  id: string; student_id: string; student_first_name: string; student_last_name: string
  academic_period_id: string; academic_period_name: string; assigned_to: string
  assigned_email: string; intervention_type: string; priority: string; objective: string
  action_plan: string[]; source_risk_level: string | null; source_risk_score: number | null
  follow_up_date: string; status: 'PLANNED' | 'IN_PROGRESS' | 'COMPLETED' | 'CANCELLED'
  outcome: string | null; created_at: string
}
export type TeacherInterventionSummary = {
  assigned_to: string; email: string; planned: number; in_progress: number
  completed: number; overdue_followups: number
}
export type CreateStudentSupportIntervention = {
  student_id: string; academic_period_id: string; assigned_to: string
  intervention_type: string; priority: string; objective: string
  action_plan: string[]; follow_up_date: string
  source_risk_level?: string; source_risk_score?: number
}
export const createStudentSupportIntervention = (data: CreateStudentSupportIntervention) =>
  apiRequest<StudentSupportIntervention>('/pedagogy/interventions', {
    method: 'POST', body: JSON.stringify(data), authenticated: true,
  })
export const listStudentInterventions = () =>
  apiRequest<StudentSupportIntervention[]>('/pedagogy/interventions', { authenticated: true })
export const listMyStudentInterventions = () =>
  apiRequest<StudentSupportIntervention[]>('/pedagogy/interventions/my', { authenticated: true })
export const getTeacherInterventionSummary = () =>
  apiRequest<TeacherInterventionSummary[]>('/pedagogy/interventions/teacher-summary', { authenticated: true })
export const updateStudentInterventionStatus = (id: string, status: string, outcome?: string) =>
  apiRequest<StudentSupportIntervention>(`/pedagogy/interventions/${id}/status`, {
    method: 'POST', body: JSON.stringify({ status, outcome }), authenticated: true,
  })
