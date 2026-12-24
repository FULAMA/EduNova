import { apiRequest } from '../../shared/api/client'
import { getSession } from '../auth/services/auth.storage'

export type AdmissionStatus =
  | 'DRAFT' | 'SUBMITTED' | 'UNDER_REVIEW' | 'INCOMPLETE' | 'READY_FOR_DECISION'
  | 'ACCEPTED' | 'REFUSED' | 'CANCELLED' | 'EXPIRED'

export type AdmissionApplication = {
  id: string
  tenant_id: string
  first_name: string
  last_name: string
  candidate_data: Record<string, string | number | boolean>
  target_year_id: string | null
  target_class_id: string | null
  target_option_id: string | null
  status: AdmissionStatus
  created_by: string
  updated_by: string
  created_at: string
  updated_at: string
  version: number
  submitted_at: string | null
  review_due_at: string | null
  complement_due_at: string | null
  reviewer_id: string | null
  decision_by: string | null
  decision_at: string | null
  decision_reason: string | null
  policy_version: number | null
  matched_student_id: string | null
  create_new_confirmed_by: string | null
  duplicate_resolution_reason: string | null
  converted_student_id: string | null
  converted_enrollment_id: string | null
  converted_assignment_id: string | null
  converted_at: string | null
}

export type AdmissionDocumentRule = {
  category: string
  required: boolean
  mime_types: Array<'application/pdf' | 'image/jpeg' | 'image/png'>
  max_bytes: number
}

export type AdmissionPolicy = {
  tenant_id: string
  version: number
  required_fields: string[]
  document_rules: AdmissionDocumentRule[]
  allowed_year_ids: string[]
  allowed_class_ids: string[]
  review_days: number | null
  complement_days: number | null
  expiration_days: number | null
  created_by: string
  created_at: string
}

export type AdmissionOptions = {
  years: Array<{ id: string; label: string }>
  classes: Array<{ id: string; name: string; options: Array<{ id: string; name: string }> }>
}

export type AdmissionDocument = {
  id: string
  application_id: string
  category: string
  title: string
  filename: string
  mime_type: string
  file_size: number
  sha256: string
  status: 'PENDING' | 'VERIFIED' | 'REJECTED' | 'REPLACEMENT_REQUESTED' | 'SUPERSEDED' | 'ARCHIVED'
  verification_reason: string | null
  uploaded_by: string
  uploaded_at: string
  verified_by: string | null
  verified_at: string | null
  replaces_document_id: string | null
}

type CandidatePayload = {
  first_name: string
  last_name: string
  candidate_data: Record<string, string>
  target_year_id: string
  target_class_id: string
  target_option_id?: string | null
}

export function getAdmissionPolicy(): Promise<AdmissionPolicy | null> {
  return apiRequest('/admissions/policy', { authenticated: true })
}

export function getAdmissionOptions(): Promise<AdmissionOptions> {
  return apiRequest('/admissions/options', { authenticated: true })
}


export function saveAdmissionPolicy(payload: Omit<AdmissionPolicy, 'tenant_id' | 'version' | 'created_by' | 'created_at'>) {
  return apiRequest<AdmissionPolicy>('/admissions/policy', {
    method: 'PUT', authenticated: true, body: JSON.stringify(payload),
  })
}

export function listAdmissionApplications(status?: string, offset = 0, limit = 50): Promise<AdmissionApplication[]> {
  const params = new URLSearchParams({ offset: String(offset), limit: String(limit) })
  if (status) params.set('status', status)
  const query = `?${params.toString()}`
  return apiRequest(`/admissions/applications${query}`, { authenticated: true })
}

export type AdmissionAuditEvent = {
  id: string
  actor_user_id: string
  action: string
  from_status: AdmissionStatus | null
  to_status: AdmissionStatus | null
  reason: string | null
  details: Record<string, unknown>
  application_version: number
  occurred_at: string
}

export function getAdmissionHistory(id: string): Promise<AdmissionAuditEvent[]> {
  return apiRequest(`/admissions/applications/${encodeURIComponent(id)}/history`, { authenticated: true })
}

export function createAdmissionApplication(payload: CandidatePayload): Promise<AdmissionApplication> {
  return apiRequest('/admissions/applications', {
    method: 'POST', authenticated: true, body: JSON.stringify(payload),
  })
}

export function updateAdmissionApplication(id: string, version: number, payload: CandidatePayload): Promise<AdmissionApplication> {
  return apiRequest(`/admissions/applications/${encodeURIComponent(id)}`, {
    method: 'PATCH', authenticated: true, body: JSON.stringify({ ...payload, version }),
  })
}

export function submitAdmissionApplication(id: string, version: number) {
  return action(id, 'submit', { version })
}

export function startAdmissionReview(id: string, version: number) {
  return action(id, 'review', { version })
}

export function requestAdmissionComplement(id: string, version: number, reason: string) {
  return action(id, 'complement', { version, reason })
}

export function resumeAdmissionReview(id: string, version: number) {
  return action(id, 'resume-review', { version })
}

export function prepareAdmissionDecision(id: string, version: number) {
  return action(id, 'prepare-decision', { version })
}

export function decideAdmission(id: string, version: number, accepted: boolean, reason: string) {
  return action(id, accepted ? 'accept' : 'refuse', { version, reason })
}

export function cancelAdmission(id: string, version: number, reason: string) {
  return action(id, 'cancel', { version, reason })
}

export function resolveAdmissionIdentity(id: string, payload: {
  version: number; student_id?: string; confirm_new_student?: boolean; reason: string
}) {
  return action(id, 'resolve-identity', payload)
}

export type AdmissionConversion = {
  application: AdmissionApplication
  student_id: string
  enrollment_id: string
  assignment_id: string
  already_converted: boolean
}

export function convertAdmission(id: string, version: number): Promise<AdmissionConversion> {
  return apiRequest<AdmissionConversion>(`/admissions/applications/${encodeURIComponent(id)}/convert`, {
    method: 'POST', authenticated: true, body: JSON.stringify({ version }),
  })
}

export function listAdmissionDocuments(id: string): Promise<AdmissionDocument[]> {
  return apiRequest(`/admissions/applications/${encodeURIComponent(id)}/documents`, { authenticated: true })
}

export function listAdmissionDocumentRules(id: string): Promise<AdmissionDocumentRule[]> {
  return apiRequest(`/admissions/applications/${encodeURIComponent(id)}/document-rules`, { authenticated: true })
}

export async function uploadAdmissionDocument(id: string, file: File, category: string, replacesDocumentId?: string) {
  const contentBase64 = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader()
    reader.onerror = () => reject(new Error('Lecture du fichier impossible.'))
    reader.onload = () => {
      const result = String(reader.result || '')
      resolve(result.slice(result.indexOf(',') + 1))
    }
    reader.readAsDataURL(file)
  })
  return apiRequest(`/admissions/applications/${encodeURIComponent(id)}/documents`, {
    method: 'POST', authenticated: true,
    body: JSON.stringify({ category, title: file.name, filename: file.name,
      mime_type: file.type, content_base64: contentBase64,
      replaces_document_id: replacesDocumentId ?? null }),
  })
}

export function updateAdmissionDocument(id: string, documentId: string, status: string, reason?: string): Promise<AdmissionDocument> {
  return apiRequest<AdmissionDocument>(`/admissions/applications/${encodeURIComponent(id)}/documents/${encodeURIComponent(documentId)}/status`, {
    method: 'POST', authenticated: true, body: JSON.stringify({ status, reason }),
  })
}

export async function downloadAdmissionDocument(applicationId: string, document: AdmissionDocument): Promise<void> {
  const session = getSession()
  if (!session) throw new Error('Votre session a expiré. Reconnectez-vous puis réessayez.')
  const baseUrl = (import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8017').replace(/\/$/, '')
  const response = await fetch(`${baseUrl}/admissions/applications/${encodeURIComponent(applicationId)}/documents/${encodeURIComponent(document.id)}/download`, {
    headers: { Authorization: `Bearer ${session.accessToken}`, Accept: document.mime_type },
    credentials: 'include',
  })
  if (!response.ok) {
    const payload = await response.json().catch(() => null) as { detail?: string } | null
    throw new Error(payload?.detail || 'Le téléchargement de la pièce a échoué.')
  }
  const url = URL.createObjectURL(await response.blob())
  const link = window.document.createElement('a')
  link.href = url
  link.download = document.filename
  link.click()
  URL.revokeObjectURL(url)
}

export function expireOverdueAdmissions() {
  return apiRequest<{ expired_count: number }>('/admissions/applications/expire-overdue', {
    method: 'POST', authenticated: true,
  })
}

function action(id: string, name: string, payload: Record<string, unknown>): Promise<AdmissionApplication> {
  return apiRequest<AdmissionApplication>(`/admissions/applications/${encodeURIComponent(id)}/${name}`, {
    method: 'POST', authenticated: true, body: JSON.stringify(payload),
  })
}
