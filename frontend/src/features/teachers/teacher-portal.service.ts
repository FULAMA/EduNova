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

export type TeacherRosterStudent = {
  id: string
  first_name: string
  last_name: string
  registration_number: string | null
}

export function getMyTeacherAssignments(): Promise<TeacherAssignment[]> {
  return apiRequest<TeacherAssignment[]>('/teacher/assignments', { authenticated: true })
}

export function getMyAssignedClassStudents(
  academicClassId: string,
  academicYearId: string,
): Promise<TeacherRosterStudent[]> {
  return apiRequest<TeacherRosterStudent[]>(
    `/teacher/assignments/${academicClassId}/${academicYearId}/students`,
    { authenticated: true },
  )
}


export type TeacherGradePeriod = {
  id: string
  name: string
  start_date: string
  end_date: string
}

export type TeacherGradebookRow = {
  student_id: string
  first_name: string
  last_name: string
  registration_number: string | null
  record_status: 'MISSING' | 'DRAFT' | 'VALIDATED'
  record_version: number | null
  grading_scale: number | null
  average: number | null
  entry_status: 'RECORDED' | 'READY' | 'MISSING_RECORD' | 'COMPETENCY_MODE' | 'LOCKED'
  can_enter: boolean
}

export type TeacherGradebook = {
  academic_class_id: string
  academic_year_id: string
  subject_id: string
  academic_period_id: string
  period_name: string
  students: TeacherGradebookRow[]
}

export function getMyGradeEntryPeriods(
  assignment: TeacherAssignment,
): Promise<TeacherGradePeriod[]> {
  return apiRequest<TeacherGradePeriod[]>(
    `/teacher/assignments/${assignment.academic_class_id}/${assignment.academic_year_id}/${assignment.subject_id}/periods`,
    { authenticated: true },
  )
}

export function getMyGradebook(
  assignment: TeacherAssignment,
  periodId: string,
): Promise<TeacherGradebook> {
  return apiRequest<TeacherGradebook>(
    `/teacher/assignments/${assignment.academic_class_id}/${assignment.academic_year_id}/${assignment.subject_id}/gradebook/${periodId}`,
    { authenticated: true },
  )
}

export function saveTeacherSubjectAverage(
  studentId: string,
  periodId: string,
  subjectId: string,
  average: number,
): Promise<{ subject_id: string; average: number; coefficient: number }> {
  return apiRequest(
    `/academic-records/${studentId}/${periodId}/subjects`,
    {
      method: 'POST',
      authenticated: true,
      body: JSON.stringify({ subject_id: subjectId, average }),
    },
  )
}
