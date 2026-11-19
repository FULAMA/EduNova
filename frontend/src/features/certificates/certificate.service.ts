import { apiRequest } from "../../shared/api/client"

export interface CertificateResponse {
  id: string
  student_id: string
  certificate_type: string
  status: string
  qr_verification_code: string
  academic_year: string
  generated_at: string
}

export interface CertificateVerification {
  valid: boolean
  certificate_type: string | null
  student_name: string | null
  academic_year: string | null
  generated_at: string | null
  status: string | null
  message: string
}

export async function generateCertificate(
  studentId: string,
  certificateType: string,
  academicYear: string,
): Promise<CertificateResponse> {
  return apiRequest<CertificateResponse>(`/students/${encodeURIComponent(studentId)}/certificates`, {
    method: "POST",
    authenticated: true,
    body: JSON.stringify({
      certificate_type: certificateType,
      academic_year: academicYear,
    }),
  })
}

export async function listStudentCertificates(
  studentId: string,
): Promise<CertificateResponse[]> {
  return apiRequest<CertificateResponse[]>(`/students/${encodeURIComponent(studentId)}/certificates`, { authenticated: true })
}

export async function verifyCertificate(
  qrCode: string,
): Promise<CertificateVerification> {
  return apiRequest<CertificateVerification>(`/certificates/verify/${encodeURIComponent(qrCode)}`)
}

export function getCertificatePdfUrl(certificateId: string): string {
  return `/certificates/${certificateId}/pdf`
}
