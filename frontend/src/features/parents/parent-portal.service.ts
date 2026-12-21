import { apiRequest, apiRequestBlob } from '../../shared/api/client'

export type ParentChild = {
  student: {
    id: string
    first_name: string
    last_name: string
    email: string | null
    registration_number: string | null
    active: boolean
  }
  relationship_type: string
}

export type ParentReportCard = {
  id: string
  academic_period_id: string
  report_version: number
  status: 'ISSUED'
  issued_at: string | null
}

export type ParentBillingItem = {
  charge_id: string
  fee_name: string
  class_name: string | null
  academic_year_label: string | null
  period_name: string | null
  currency: 'USD' | 'CDF'
  amount_due: string
  amount_paid: string
  amount_waived: string
  amount_remaining: string
  due_date: string | null
  status: string
}

export type ParentAcademicPeriod = {
  id: string
  name: string
  start_date: string
  end_date: string
}

export type ParentAttendanceRecord = {
  id: string
  attendance_date: string
  status: 'PRESENT' | 'ABSENT' | 'LATE'
  justified: boolean
}

export function getChildBillingSummary(studentId: string): Promise<{ balances: Array<{ currency: string; total_charged: string; total_paid: string; outstanding: string }>; items: ParentBillingItem[] }> {
  return apiRequest(`/parent-portal/students/${encodeURIComponent(studentId)}/billing/summary`, { authenticated: true })
}

export function getParentChildren(): Promise<ParentChild[]> {
  return apiRequest<ParentChild[]>('/parent-portal/students', { authenticated: true })
}

export function getChildAcademicPeriods(studentId: string): Promise<ParentAcademicPeriod[]> {
  return apiRequest<ParentAcademicPeriod[]>(
    `/parent-portal/students/${encodeURIComponent(studentId)}/periods`,
    { authenticated: true },
  )
}

export function getChildAttendance(studentId: string, academicPeriodId: string): Promise<ParentAttendanceRecord[]> {
  const query = new URLSearchParams({ academic_period_id: academicPeriodId })
  return apiRequest<ParentAttendanceRecord[]>(
    `/parent-portal/students/${encodeURIComponent(studentId)}/attendance?${query.toString()}`,
    { authenticated: true },
  )
}

export function getChildReportCards(studentId: string): Promise<ParentReportCard[]> {
  return apiRequest<ParentReportCard[]>(
    `/parent-portal/students/${encodeURIComponent(studentId)}/report-cards`,
    { authenticated: true },
  )
}

export function downloadChildReportCardPdf(
  studentId: string,
  reportCardId: string,
): Promise<Blob> {
  return apiRequestBlob(
    `/parent-portal/students/${encodeURIComponent(studentId)}/report-cards/${encodeURIComponent(reportCardId)}/pdf`,
    { authenticated: true },
  )
}
