import { apiRequest } from '../../shared/api/client'

export type TeacherAssignment = {
  tenant_id: string
  teacher_user_id: string
  academic_class_id: string
  academic_class_label: string | null
  subject_id: string
  subject_label: string | null
  academic_year_id: string
  academic_year_label: string | null
  assigned_by: string
  assigned_at: string
}

export type TeacherPeriod = { id: string; name: string }
export type TeacherWorkItem = {
  student_id: string
  first_name: string
  last_name: string
  has_record: boolean
  record_status: string | null
  record_version: number | null
}
export type TeacherWorkList = {
  academic_class_id: string
  subject_id: string
  academic_period_id: string
  class_label: string
  subject_label: string
  period_label: string
  items: TeacherWorkItem[]
}

export function getTeacherPeriods(academicYearId: string): Promise<TeacherPeriod[]> {
  const query = new URLSearchParams({ academic_year_id: academicYearId })
  return apiRequest(`/teacher/workbench/periods?${query}`, { authenticated: true })
}

export function getTeacherWorkList(classId: string, subjectId: string, periodId: string): Promise<TeacherWorkList> {
  return apiRequest(`/teacher/workbench/classes/${encodeURIComponent(classId)}/subjects/${encodeURIComponent(subjectId)}/periods/${encodeURIComponent(periodId)}`, { authenticated: true })
}

export function addTeacherDraftResult(classId: string, studentId: string, periodId: string, subjectId: string, average: number) {
  return apiRequest(`/teacher/workbench/classes/${encodeURIComponent(classId)}/students/${encodeURIComponent(studentId)}/periods/${encodeURIComponent(periodId)}/subjects/${encodeURIComponent(subjectId)}/draft-result`, {
    method: 'POST', authenticated: true, body: JSON.stringify({ average }),
  })
}

export function getMyTeacherAssignments(): Promise<TeacherAssignment[]> {
  return apiRequest<TeacherAssignment[]>('/teacher/assignments', { authenticated: true })
}
