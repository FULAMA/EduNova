import { apiRequest } from '../../../shared/api/client'

export type StudentGuardian = {
  relationship_id: string
  guardian_id: string
  student_id: string
  full_name: string
  phone: string | null
  email: string | null
  relationship_type: 'FATHER' | 'MOTHER' | 'LEGAL_GUARDIAN' | 'GRANDPARENT' | 'UNCLE_AUNT' | 'SIBLING' | 'OTHER'
  is_emergency_contact: boolean
  can_pick_up: boolean
  effective_from: string
  effective_until: string | null
  status: 'ACTIVE' | 'ENDED'
}

export type StudentGuardianDraft = {
  full_name: string
  phone: string
  email: string
  relationship_type: StudentGuardian['relationship_type']
  is_emergency_contact: boolean
  can_pick_up: boolean
}

export type StudentGuardianContactDraft = Pick<StudentGuardian, 'full_name'> & {
  phone: string
  email: string
}

const endpoint = (studentId: string) => `/students/${encodeURIComponent(studentId)}/guardians`

export function listStudentGuardians(studentId: string): Promise<StudentGuardian[]> {
  return apiRequest(endpoint(studentId), { authenticated: true })
}

export function addStudentGuardian(studentId: string, draft: StudentGuardianDraft): Promise<StudentGuardian> {
  return apiRequest(endpoint(studentId), {
    method: 'POST', authenticated: true,
    body: JSON.stringify({
      ...draft,
      phone: draft.phone.trim() || null,
      email: draft.email.trim() || null,
    }),
  })
}

export function updateStudentGuardian(
  studentId: string, relationshipId: string, draft: StudentGuardianContactDraft,
): Promise<StudentGuardian> {
  return apiRequest(`${endpoint(studentId)}/${encodeURIComponent(relationshipId)}`, {
    method: 'PUT', authenticated: true,
    body: JSON.stringify({
      full_name: draft.full_name.trim(),
      phone: draft.phone.trim() || null,
      email: draft.email.trim() || null,
    }),
  })
}

export function endStudentGuardian(studentId: string, relationshipId: string): Promise<void> {
  return apiRequest(`${endpoint(studentId)}/${encodeURIComponent(relationshipId)}/end`, {
    method: 'POST', authenticated: true,
  })
}
