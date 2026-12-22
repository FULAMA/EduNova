import { apiRequest } from '../../shared/api/client'
import type { TeacherAssignment, TeacherGradePeriod, TeacherRosterStudent } from './teacher-portal.service'

export type AssessmentType = 'QUIZ' | 'HOMEWORK' | 'TEST' | 'EXAM' | 'ORAL' | 'PRACTICAL' | 'PROJECT'
export type Assessment = {
  id: string
  title: string
  assessment_type: AssessmentType
  assessment_date: string
  maximum_score: number
  weight: number
  status: 'DRAFT' | 'PUBLISHED' | 'CLOSED'
  review_status: 'DRAFT' | 'SUBMITTED' | 'APPROVED' | 'CHANGES_REQUESTED'
  version: number
  grades_count: number
  review_note: string | null
}
export type AssessmentGrade = {
  id: string
  student_id: string
  score: number
  feedback: string | null
  version: number
}

function scopeQuery(assignment: TeacherAssignment, periodId: string) {
  const query = new URLSearchParams({
    academic_class_id: assignment.academic_class_id,
    academic_year_id: assignment.academic_year_id,
    subject_id: assignment.subject_id,
    academic_period_id: periodId,
  })
  return query.toString()
}

export function listAssessmentPeriods(assignment: TeacherAssignment): Promise<TeacherGradePeriod[]> {
  return apiRequest(
    `/teacher/assignments/${assignment.academic_class_id}/${assignment.academic_year_id}/${assignment.subject_id}/periods`,
    { authenticated: true },
  )
}

export function listAssessmentRoster(assignment: TeacherAssignment): Promise<TeacherRosterStudent[]> {
  return apiRequest(
    `/teacher/assignments/${assignment.academic_class_id}/${assignment.academic_year_id}/students`,
    { authenticated: true },
  )
}

export function listAssessments(assignment: TeacherAssignment, periodId: string): Promise<Assessment[]> {
  return apiRequest(`/assessments?${scopeQuery(assignment, periodId)}`, { authenticated: true })
}

export function listAssessmentsForReview(scope: {
  academic_class_id: string
  academic_year_id: string
  subject_id: string
  academic_period_id: string
}): Promise<Assessment[]> {
  return apiRequest(`/assessments?${new URLSearchParams(scope).toString()}`, { authenticated: true })
}

export type AssessmentGradeReview = AssessmentGrade & {
  first_name: string
  last_name: string
  registration_number: string | null
}

export function publishAssessment(assessmentId: string, expectedVersion: number) {
  return apiRequest(`/assessments/${encodeURIComponent(assessmentId)}/publish`, {
    method: 'POST', authenticated: true,
    body: JSON.stringify({ expected_version: expectedVersion }),
  })
}

export function requestAssessmentChanges(assessmentId: string, expectedVersion: number, note: string) {
  return apiRequest(`/assessments/${encodeURIComponent(assessmentId)}/request-changes`, {
    method: 'POST', authenticated: true,
    body: JSON.stringify({ expected_version: expectedVersion, note }),
  })
}

export function consolidateAssessments(scope: {
  academic_class_id: string
  academic_year_id: string
  subject_id: string
  academic_period_id: string
}) {
  return apiRequest<{ consolidated: number; unchanged: number }>('/assessments/gradebook/consolidate', {
    method: 'POST', authenticated: true, body: JSON.stringify(scope),
  })
}

export function createAssessment(assignment: TeacherAssignment, input: {
  academic_period_id: string
  title: string
  assessment_type: AssessmentType
  assessment_date: string
  maximum_score: number
  weight: number
}): Promise<Pick<Assessment, 'id' | 'title' | 'status'>> {
  return apiRequest('/assessments', {
    method: 'POST', authenticated: true,
    body: JSON.stringify({
      ...input,
      academic_year_id: assignment.academic_year_id,
      academic_class_id: assignment.academic_class_id,
      subject_id: assignment.subject_id,
    }),
  })
}

export function listAssessmentGrades(assessmentId: string): Promise<AssessmentGradeReview[]> {
  return apiRequest(`/assessments/${encodeURIComponent(assessmentId)}/grades`, { authenticated: true })
}

export function recordAssessmentGrade(assessmentId: string, studentId: string, score: number) {
  return apiRequest(`/assessments/${encodeURIComponent(assessmentId)}/grades`, {
    method: 'POST', authenticated: true,
    body: JSON.stringify({ student_id: studentId, score }),
  })
}

export function correctAssessmentGrade(
  assessmentId: string,
  studentId: string,
  payload: { score: number; expected_version: number; reason: string },
) {
  return apiRequest(`/assessments/${encodeURIComponent(assessmentId)}/grades/${encodeURIComponent(studentId)}`, {
    method: 'PUT', authenticated: true, body: JSON.stringify(payload),
  })
}

export function submitAssessment(assessmentId: string) {
  return apiRequest(`/assessments/${encodeURIComponent(assessmentId)}/submit`, {
    method: 'POST', authenticated: true,
  })
}
