import { apiRequest, apiRequestBlob } from '../../../shared/api/client'

export type StudentDocument = {
  id: string
  student_id: string
  document_type: string
  title: string
  filename: string
  mime_type: string
  file_size: number
  sha256: string
  issued_on: string | null
  expires_on: string | null
  description: string | null
  status: 'ACTIVE' | 'ARCHIVED'
  uploaded_at: string
  archived_at: string | null
}

export type StudentDossierTimelineEvent = {
  id: string
  category: 'LIFECYCLE' | 'GUARDIAN' | 'DOCUMENT' | 'OFFICIAL_DOCUMENT' | 'DOCUMENT_REQUEST'
  action: string
  details: string
  actor_id: string
  actor_role: string | null
  occurred_at: string
}

const endpoint = (studentId: string) => `/students/${encodeURIComponent(studentId)}/documents`

export const documentTypeLabels: Record<string, string> = {
  BIRTH_CERTIFICATE: 'Acte de naissance',
  IDENTITY_DOCUMENT: "Pièce d'identité",
  PHOTO: 'Photo',
  MEDICAL_CERTIFICATE: 'Certificat médical',
  PREVIOUS_REPORT_CARD: 'Bulletin antérieur',
  TRANSFER_CERTIFICATE: 'Certificat de transfert',
  ENROLLMENT_FORM: "Fiche d'inscription",
  PARENT_AUTHORIZATION: 'Autorisation parentale',
  OTHER: 'Autre document',
}

export function listStudentDocuments(studentId: string): Promise<StudentDocument[]> {
  return apiRequest(endpoint(studentId), { authenticated: true })
}

export function listStudentDossierTimeline(studentId: string): Promise<StudentDossierTimelineEvent[]> {
  return apiRequest(`${endpoint(studentId)}/timeline`, { authenticated: true })
}

export async function uploadStudentDocument(
  studentId: string, file: File, metadata: {
    document_type: string; title: string; issued_on: string; expires_on: string; description: string
  },
): Promise<StudentDocument> {
  const contentBase64 = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => {
      const result = String(reader.result ?? '')
      const separator = result.indexOf(',')
      if (separator < 0) reject(new Error('Lecture du fichier impossible.'))
      else resolve(result.slice(separator + 1))
    }
    reader.onerror = () => reject(new Error('Lecture du fichier impossible.'))
    reader.readAsDataURL(file)
  })
  return apiRequest(endpoint(studentId), {
    method: 'POST', authenticated: true,
    body: JSON.stringify({
      ...metadata,
      issued_on: metadata.issued_on || null,
      expires_on: metadata.expires_on || null,
      description: metadata.description.trim() || null,
      filename: file.name,
      mime_type: file.type,
      content_base64: contentBase64,
    }),
  })
}

export function archiveStudentDocument(studentId: string, documentId: string): Promise<void> {
  return apiRequest(`${endpoint(studentId)}/${encodeURIComponent(documentId)}/archive`, {
    method: 'POST', authenticated: true,
  })
}

export function downloadStudentDocument(studentId: string, documentId: string): Promise<Blob> {
  return apiRequestBlob(`${endpoint(studentId)}/${encodeURIComponent(documentId)}/download`, {
    authenticated: true,
  })
}
