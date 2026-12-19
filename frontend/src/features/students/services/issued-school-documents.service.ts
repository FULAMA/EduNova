import { apiRequest, apiRequestBlob } from '../../../shared/api/client'

export type OfficialSchoolDocument = {
  id: string
  student_id: string
  document_type: 'ENROLLMENT_CERTIFICATE' | 'SCHOOLING_CERTIFICATE'
  document_number: string
  issued_at: string
  pdf_sha256: string
  template_version: string
}

const endpoint = (studentId: string) => `/students/${encodeURIComponent(studentId)}/official-documents`

export function listOfficialSchoolDocuments(studentId: string): Promise<OfficialSchoolDocument[]> {
  return apiRequest(endpoint(studentId), { authenticated: true })
}

export function issueOfficialSchoolDocument(
  studentId: string,
  documentType: OfficialSchoolDocument['document_type'],
): Promise<OfficialSchoolDocument> {
  return apiRequest(endpoint(studentId), {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify({ document_type: documentType }),
  })
}

export function downloadOfficialSchoolDocument(studentId: string, documentId: string): Promise<Blob> {
  return apiRequestBlob(`${endpoint(studentId)}/${encodeURIComponent(documentId)}/download`, {
    authenticated: true,
  })
}
