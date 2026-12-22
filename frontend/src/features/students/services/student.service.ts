import { apiRequest } from '../../../shared/api/client'
import type { Student } from '../types/student.types'
import { personalDetailFields, personalDetailsPayload, type StudentPersonalDetails } from '../types/student-personal-details'
import type { AcademicRecord, AcademicPeriod, AcademicPeriodId, AcademicRecordHistory, Deliberation, EligibleSubject } from '../types/student-detail.types'

type StudentSummaryResponse = Partial<StudentPersonalDetails> & {
  id: string
  first_name: string
  last_name: string
  email: string | null
  phone?: string | null
  registration_number?: string | null
  active: boolean
  status?: 'ENROLLED' | 'SUSPENDED' | 'GRADUATED' | 'WITHDRAWN'
  potential_duplicates?: Array<{
    id: string
    first_name: string
    last_name: string
    registration_number?: string | null
  }>
}

export type EligibleAcademicPeriod = {
  id: string
  name: string
  academic_year_id: string
  academic_year_label: string
  has_record?: boolean
}

export type { EligibleSubject }

function toStudent(student: StudentSummaryResponse): Student {
  return {
    id: student.id,
    firstName: student.first_name,
    lastName: student.last_name,
    email: student.email,
    ...(student.phone !== undefined ? { phone: student.phone } : {}),
    ...(student.registration_number !== undefined ? { studentNumber: student.registration_number } : {}),
    ...('post_name' in student ? {
      personalDetails: Object.fromEntries(personalDetailFields.map((field) => [field, student[field] ?? null])) as StudentPersonalDetails,
    } : {}),
    status: student.status === 'GRADUATED'
      ? 'graduated'
      : student.status === 'WITHDRAWN'
        ? 'withdrawn'
        : student.status === 'SUSPENDED'
          ? 'suspended'
          : student.status === 'ENROLLED'
            ? 'active'
            : student.active ? 'active' : 'inactive',
    ...(student.potential_duplicates ? {
      potentialDuplicates: student.potential_duplicates.map((candidate) => ({
        id: candidate.id,
        firstName: candidate.first_name,
        lastName: candidate.last_name,
        registrationNumber: candidate.registration_number,
      })),
    } : {}),
  }
}

export async function listStudents(): Promise<Student[]> {
  const students = await apiRequest<StudentSummaryResponse[]>('/students', {
    authenticated: true,
  })

  return students.map(toStudent)
}

export async function createStudent(payload: {
  firstName: string
  lastName: string
  email?: string
  phone?: string
  studentNumber?: string
  personalDetails?: Partial<StudentPersonalDetails>
}): Promise<Student> {
  const student = await apiRequest<StudentSummaryResponse>('/students', {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify({
      first_name: payload.firstName,
      last_name: payload.lastName,
      email: payload.email?.trim() ? payload.email.trim() : null,
      phone: payload.phone?.trim() ? payload.phone.trim() : null,
      registration_number: payload.studentNumber?.trim() ? payload.studentNumber.trim() : null,
      ...personalDetailsPayload(payload.personalDetails ?? {}),
    }),
  })

  return toStudent(student)
}

export async function getStudent(studentId: string): Promise<Student> {
  const student = await apiRequest<StudentSummaryResponse>(
    `/students/${encodeURIComponent(studentId)}/profile`,
    { authenticated: true },
  )

  return toStudent(student)
}

export async function updateStudent(
  studentId: string,
  payload: { firstName: string; lastName: string; email?: string | null; phone?: string | null; studentNumber?: string | null; personalDetails?: Partial<StudentPersonalDetails> },
): Promise<Student> {
  const student = await apiRequest<StudentSummaryResponse>(
    `/students/${encodeURIComponent(studentId)}`,
    {
      method: 'PUT',
      authenticated: true,
      body: JSON.stringify({
        first_name: payload.firstName.trim(),
        last_name: payload.lastName.trim(),
        email: payload.email?.trim() || null,
        phone: payload.phone?.trim() || null,
        registration_number: payload.studentNumber?.trim() || null,
        ...personalDetailsPayload(payload.personalDetails ?? {}),
      }),
    },
  )

  return toStudent(student)
}

export async function listStudentAcademicPeriods(studentId: string): Promise<AcademicPeriod[]> {
  return apiRequest<AcademicPeriod[]>(
    `/academic-records/students/${encodeURIComponent(studentId)}/periods`,
    { authenticated: true },
  )
}

export function listEligibleStudentPeriods(studentId: string): Promise<EligibleAcademicPeriod[]> {
  return apiRequest(`/academic-records/students/${encodeURIComponent(studentId)}/available-periods`, {
    authenticated: true,
  })
}

export function listEligibleStudentSubjects(studentId: string, periodId: string): Promise<EligibleSubject[]> {
  return apiRequest(`/academic-records/students/${encodeURIComponent(studentId)}/periods/${encodeURIComponent(periodId)}/subjects`, {
    authenticated: true,
  })
}

export function createStudentAcademicRecord(studentId: string, periodId: string, totalCredits: number) {
  return apiRequest('/academic-records', {
    method: 'POST', authenticated: true,
    body: JSON.stringify({ student_id: studentId, academic_period_id: periodId, total_credits: totalCredits }),
  })
}

export function addStudentSubjectResult(
  studentId: string, periodId: string, subjectId: string, average: number,
  audit: { reason: string; provenance: string },
) {
  return apiRequest(`/academic-records/${encodeURIComponent(studentId)}/${encodeURIComponent(periodId)}/subjects`, {
    method: 'POST', authenticated: true,
    body: JSON.stringify({ subject_id: subjectId, average, ...audit }),
  })
}

export async function getStudentAcademicRecord(
  studentId: string,
  academicPeriodId: AcademicPeriodId,
): Promise<AcademicRecord> {
  return apiRequest<AcademicRecord>(
    `/academic-records/${encodeURIComponent(studentId)}/${encodeURIComponent(academicPeriodId)}`,
    { authenticated: true },
  )
}

export function getStudentDeliberation(studentId: string, academicPeriodId: AcademicPeriodId): Promise<Deliberation> {
  return apiRequest<Deliberation>(
    `/academic-records/${encodeURIComponent(studentId)}/${encodeURIComponent(academicPeriodId)}/deliberation`,
    { authenticated: true },
  )
}

export function prepareStudentDeliberation(studentId: string, academicPeriodId: AcademicPeriodId): Promise<Deliberation> {
  return apiRequest<Deliberation>(
    `/academic-records/${encodeURIComponent(studentId)}/${encodeURIComponent(academicPeriodId)}/deliberation`,
    { method: 'POST', authenticated: true },
  )
}

export function validateStudentDeliberation(
  deliberationId: string,
  expectedVersion: number,
): Promise<Deliberation> {
  return apiRequest<Deliberation>(
    '/academic-records/deliberations/' + encodeURIComponent(deliberationId) + '/validate',
    {
      method: 'POST',
      authenticated: true,
      body: JSON.stringify({ expected_version: expectedVersion }),
    },
  )
}

export type AdministrativeReportCard = {
  id: string
  student_id: string
  academic_period_id: string
  deliberation_id: string
  deliberation_version: number
  record_version: number
  report_version: number
  status: 'DRAFT' | 'ISSUED' | 'SUPERSEDED'
  snapshot_hash: string
  issued_at: string | null
}

export function listAdministrativeReportCards(studentId: string): Promise<AdministrativeReportCard[]> {
  return apiRequest(`/report-cards/admin/students/${encodeURIComponent(studentId)}`, { authenticated: true })
}

export function prepareAdministrativeReportCard(studentId: string, periodId: string, deliberationId: string) {
  return apiRequest<AdministrativeReportCard>(`/report-cards/${encodeURIComponent(studentId)}/${encodeURIComponent(periodId)}/prepare`, {
    method: 'POST', authenticated: true,
    body: JSON.stringify({ deliberation_id: deliberationId }),
  })
}

export function publishAdministrativeReportCard(reportCardId: string) {
  return apiRequest<AdministrativeReportCard>(`/report-cards/${encodeURIComponent(reportCardId)}/publish`, {
    method: 'POST', authenticated: true,
  })
}

export function correctAdministrativeReportCard(reportCardId: string, deliberationId: string) {
  return apiRequest<AdministrativeReportCard>(`/report-cards/${encodeURIComponent(reportCardId)}/correct`, {
    method: 'POST', authenticated: true,
    body: JSON.stringify({ deliberation_id: deliberationId }),
  })
}

export function getStudentAcademicHistory(studentId: string, academicPeriodId: AcademicPeriodId): Promise<AcademicRecordHistory[]> {
  return apiRequest<AcademicRecordHistory[]>(
    `/academic-records/${encodeURIComponent(studentId)}/${encodeURIComponent(academicPeriodId)}/history`,
    { authenticated: true },
  )
}

export async function validateStudentAcademicRecord(
  studentId: string,
  academicPeriodId: AcademicPeriodId,
  expectedVersion: number,
): Promise<AcademicRecord> {
  return apiRequest<AcademicRecord>(
    `/academic-records/${encodeURIComponent(studentId)}/${encodeURIComponent(academicPeriodId)}/validate`,
    { method: 'POST', authenticated: true, body: JSON.stringify({ expected_version: expectedVersion }) },
  )
}

export async function correctStudentAcademicRecord(
  studentId: string,
  academicPeriodId: AcademicPeriodId,
  payload: Pick<AcademicRecord, 'general_average' | 'failed_subjects' | 'credits_obtained'> & { expected_version: number; reason: string },
): Promise<AcademicRecord> {
  return apiRequest<AcademicRecord>(
    `/academic-records/${encodeURIComponent(studentId)}/${encodeURIComponent(academicPeriodId)}/correct`,
    { method: 'POST', authenticated: true, body: JSON.stringify(payload) },
  )
}

export type StudentImportPotentialDuplicate = {
  id: string
  first_name: string
  last_name: string
  registration_number: string | null
}

export type StudentImportValidRow = {
  line: number
  values: {
    first_name: string
    last_name: string
    email: string | null
    phone: string | null
    registration_number: string | null
  }
  potential_duplicates: StudentImportPotentialDuplicate[]
}

export type StudentImportPreview = {
  preview_id: string
  total_lines: number
  valid_count: number
  error_count: number
  valid_rows: StudentImportValidRow[]
  errors: Array<{ line: number; first_name: string; last_name: string; errors: string[] }>
}

export type StudentImportCommitResult = {
  created_count: number
  failed_count: number
  created: Array<{ line: number; student_id: string; first_name: string; last_name: string; registration_number: string | null }>
  failed: Array<{ line: number; error: string }>
}

export function previewStudentImport(csvContent: string): Promise<StudentImportPreview> {
  return apiRequest('/students/import/preview', {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify({ csv_content: csvContent }),
  })
}

export function commitStudentImport(previewId: string): Promise<StudentImportCommitResult> {
  return apiRequest('/students/import/commit', {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify({ preview_id: previewId }),
  })
}
