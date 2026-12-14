import { apiRequest } from '../../shared/api/client'

export type TimetableSessionStatus = 'DRAFT' | 'PUBLISHED' | 'HELD' | 'POSTPONED' | 'CANCELLED' | 'CLOSED'
export type TimetableSession = {
  id: string; tenant_id: string; academic_class_id: string; academic_option_id: string | null; subject_id: string
  teacher_user_id: string; academic_year_id: string; session_date: string
  starts_at: string; ends_at: string; room: string | null
  status: TimetableSessionStatus; created_by: string; created_at: string
  updated_at: string; version: number
}
export type TimetableSessionList = { items: TimetableSession[]; total: number }
export type TimetableClassOption = { id: string; name: string }

export type TeacherAssignment = {
  tenant_id: string; teacher_user_id: string; academic_class_id: string
  academic_class_label: string | null; subject_id: string; subject_label: string | null
  academic_year_id: string; academic_year_label: string | null
  assigned_by: string; assigned_at: string
}
export type CreateTimetableSession = {
  academic_class_id: string; academic_option_id?: string | null; subject_id: string; teacher_user_id: string
  academic_year_id: string; session_date: string; starts_at: string
  ends_at: string; room: string | null
}
function queryString(values: Record<string, string | undefined>): string {
  const params = new URLSearchParams()
  Object.entries(values).forEach(([key, value]) => { if (value) params.set(key, value) })
  const query = params.toString()
  return query ? `?${query}` : ''
}
export function listTimetableSessions(filters: { date_from?: string; date_to?: string } = {}): Promise<TimetableSessionList> {
  return apiRequest<TimetableSessionList>(`/timetable/sessions${queryString(filters)}`, { authenticated: true })
}
export function listMyTimetableSessions(filters: { date_from?: string; date_to?: string } = {}): Promise<TimetableSessionList> {
  return apiRequest<TimetableSessionList>(`/timetable/sessions/mine${queryString(filters)}`, { authenticated: true })
}
export function listTimetableClassOptions(id: string): Promise<TimetableClassOption[]> {
  return apiRequest<TimetableClassOption[]>(`/timetable/class-options?academic_class_id=${encodeURIComponent(id)}`, { authenticated: true })
}
export function listTeacherAssignmentsByClass(id: string): Promise<TeacherAssignment[]> {
  return apiRequest<TeacherAssignment[]>(`/teacher-assignments?academic_class_id=${encodeURIComponent(id)}`, { authenticated: true })
}
export function createTimetableSession(payload: CreateTimetableSession): Promise<TimetableSession> {
  return apiRequest<TimetableSession>('/timetable/sessions', { method: 'POST', authenticated: true, body: JSON.stringify(payload) })
}
export function publishTimetableSession(id: string): Promise<TimetableSession> {
  return apiRequest<TimetableSession>(`/timetable/sessions/${encodeURIComponent(id)}/publish`, { method: 'POST', authenticated: true })
}
