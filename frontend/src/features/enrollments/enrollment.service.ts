import { apiRequest } from '../../shared/api/client'

export type AcademicYear = {
  id: string
  label: string
  start_date: string
  end_date: string
  status: 'DRAFT' | 'ACTIVE' | 'CLOSED'
}

export type StudentAssignment = {
  id: string
  student_id: string
  academic_year_id: string
  academic_class_id: string
  academic_option_id: string | null
  status: 'DRAFT' | 'ACTIVE' | 'CLOSED' | 'CANCELLED'
}

export type Enrollment = {
  id: string
  student_id: string
  academic_year_id: string
  academic_class_id: string
  enrollment_date: string
  end_date: string | null
  status: 'ACTIVE' | 'INTERNAL_TRANSFER' | 'TRANSFERRED' | 'WITHDRAWN' | 'GRADUATED'
  previous_establishment: string | null
  previous_class: string | null
  transfer_reason: string | null
}

export type EnrollmentCreateInput = {
  student_id: string
  academic_year_id: string
  academic_class_id: string
  academic_option_id?: string
  enrollment_date?: string
  previous_establishment?: string
  previous_class?: string
  transfer_reason?: string
}

export type EnrollmentTransferInput = {
  new_class_id?: string
  new_option_id?: string
  external_destination?: string
  transfer_date?: string
  reason?: string
}

export function listAcademicYears(): Promise<AcademicYear[]> {
  return apiRequest('/academic-years', { authenticated: true })
}

export function createAcademicYear(payload: Pick<AcademicYear, 'label' | 'start_date' | 'end_date'>) {
  return apiRequest<AcademicYear>('/academic-years', {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify(payload),
  })
}

export function activateAcademicYear(yearId: string) {
  return apiRequest<AcademicYear>(`/academic-years/${encodeURIComponent(yearId)}/activate`, {
    method: 'POST',
    authenticated: true,
  })
}

export function createEnrollment(payload: EnrollmentCreateInput): Promise<Enrollment> {
  return apiRequest('/enrollments', {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify(payload),
  })
}

export function listStudentEnrollments(studentId: string): Promise<Enrollment[]> {
  return apiRequest(`/enrollments/students/${encodeURIComponent(studentId)}`, {
    authenticated: true,
  })
}

export function transferEnrollment(enrollmentId: string, payload: EnrollmentTransferInput): Promise<Enrollment> {
  return apiRequest(`/enrollments/${encodeURIComponent(enrollmentId)}/transfer`, {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify(payload),
  })
}

export function listStudentAssignments(studentId: string): Promise<StudentAssignment[]> {
  return apiRequest(`/student-assignments?student_id=${encodeURIComponent(studentId)}`, {
    authenticated: true,
  })
}

export function createStudentAssignment(payload: Omit<StudentAssignment, 'id' | 'status' | 'academic_option_id'> & { academic_option_id?: string }) {
  return apiRequest<StudentAssignment>('/student-assignments', {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify(payload),
  })
}

export function changeStudentAssignmentStatus(assignmentId: string, action: 'activate' | 'cancel' | 'close') {
  return apiRequest<StudentAssignment>(`/student-assignments/${encodeURIComponent(assignmentId)}/${action}`, {
    method: 'POST',
    authenticated: true,
  })
}

export function promoteStudent(payload: {
  source_assignment_id: string
  annual_review_id: string
  target_year_id: string
  target_class_id: string
  target_option_id?: string | null
}): Promise<StudentAssignment> {
  return apiRequest<StudentAssignment>('/student-assignments/promote', {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify(payload),
  })
}

export function closeAcademicYear(yearId: string) {
  return apiRequest<AcademicYear>(`/academic-years/${encodeURIComponent(yearId)}/close`, {
    method: 'POST',
    authenticated: true,
  })
}
