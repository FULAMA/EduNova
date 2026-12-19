import { apiRequest, apiRequestBlob } from '../../../shared/api/client'

export type SchoolDocumentRequest = {
  id: string
  tenant_id: string
  student_id: string
  requester_user_id: string
  requester_role: 'PARENT' | 'STUDENT'
  document_type: 'ENROLLMENT_CERTIFICATE' | 'SCHOOLING_CERTIFICATE'
  purpose: string | null
  status: 'PENDING' | 'APPROVED' | 'REJECTED' | 'ISSUED'
  created_at: string
  reviewed_by: string | null
  reviewed_at: string | null
  decision_reason: string | null
  issued_document_id: string | null
  student_first_name: string
  student_last_name: string
  requester_email?: string | null
}

export type DocumentRequestQueueFilters = {
  status?: SchoolDocumentRequest['status'] | ''
  documentType?: SchoolDocumentRequest['document_type'] | ''
  search?: string
  createdFrom?: string
  createdTo?: string
  limit?: number
  offset?: number
}

const endpoint = (studentId: string) => `/students/${encodeURIComponent(studentId)}/document-requests`

export function listAdminDocumentRequestQueue(filters: DocumentRequestQueueFilters = {}): Promise<SchoolDocumentRequest[]> {
  const params = new URLSearchParams()
  if (filters.status) params.set('status', filters.status)
  if (filters.documentType) params.set('document_type', filters.documentType)
  if (filters.search?.trim()) params.set('search', filters.search.trim())
  if (filters.createdFrom) params.set('created_from', `${filters.createdFrom}T00:00:00+00:00`)
  if (filters.createdTo) params.set('created_to', `${filters.createdTo}T23:59:59.999999+00:00`)
  params.set('limit', String(filters.limit ?? 25))
  params.set('offset', String(filters.offset ?? 0))
  return apiRequest(`/document-requests?${params.toString()}`, { authenticated: true })
}

export function listPortalDocumentRequests(audience: 'parent' | 'student'): Promise<SchoolDocumentRequest[]> {
  return apiRequest(audience === 'parent' ? '/parent-portal/document-requests' : '/me/student/document-requests', {
    authenticated: true,
  })
}

export function createPortalDocumentRequest(
  audience: 'parent' | 'student',
  studentId: string,
  documentType: SchoolDocumentRequest['document_type'],
  purpose?: string,
): Promise<SchoolDocumentRequest> {
  return apiRequest(audience === 'parent' ? '/parent-portal/document-requests' : '/me/student/document-requests', {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify({ student_id: studentId, document_type: documentType, purpose }),
  })
}

export function listSchoolDocumentRequests(studentId: string): Promise<SchoolDocumentRequest[]> {
  return apiRequest(endpoint(studentId), { authenticated: true })
}

export function decideSchoolDocumentRequest(
  requestId: string,
  decision: 'APPROVED' | 'REJECTED',
  reason?: string,
): Promise<SchoolDocumentRequest> {
  return apiRequest(`/document-requests/${encodeURIComponent(requestId)}/decision`, {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify({ decision, reason }),
  })
}

export function issueSchoolDocumentRequest(requestId: string): Promise<SchoolDocumentRequest> {
  return apiRequest(`/document-requests/${encodeURIComponent(requestId)}/issue`, {
    method: 'POST',
    authenticated: true,
  })
}


export function downloadPortalDocumentRequest(
  audience: 'parent' | 'student',
  requestId: string,
): Promise<Blob> {
  const base = audience === 'parent' ? '/parent-portal/document-requests' : '/me/student/document-requests'
  return apiRequestBlob(`${base}/${encodeURIComponent(requestId)}/download`, {
    authenticated: true,
  })
}
