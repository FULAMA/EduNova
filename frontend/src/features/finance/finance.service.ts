import { apiRequest, apiRequestBlob } from '../../shared/api/client'

export type Currency = 'USD' | 'CDF'
export type Charge = { id: string; student_id: string; description: string; amount: string; currency: Currency; due_date: string | null; status: string }
export type Payment = { id: string; charge_id: string; student_id: string; amount: string; currency: Currency; status: string; payment_method?: string; recorded_at: string; receipt_number: string; receipt_status: string }
export type CurrencyBalance = { currency: Currency; total_charged: string; total_paid: string; total_waived: string; outstanding: string }
export type FeeStatusItem = { charge_id: string; student_id: string; registration_number: string | null; student_name: string; fee_type_id: string | null; fee_name: string; academic_year_id: string | null; academic_year_label: string | null; academic_period_id: string | null; period_name: string | null; class_id: string | null; class_name: string | null; currency: Currency; amount_due: string; amount_paid: string; amount_waived: string; amount_remaining: string; due_date: string | null; status: string }
export type BillingSummary = { charges: Charge[]; payments: Payment[]; balances?: CurrencyBalance[]; items?: FeeStatusItem[] }
export type FeeType = { id: string; name: string; description: string; category: string; amount: string; currency: Currency; academic_period_id: string | null; due_date: string | null; target_class_id: string | null; applicability: string; status: string; version: number; created_by: string; created_at: string; updated_at: string }
export type FeeAssignment = { id: string; fee_type_id: string; fee_type_version: number; student_id: string; academic_period_id: string | null; snapshot_class_id: string | null; charge_id: string; amount: string; currency: Currency; created_by: string; created_at: string }
export type ClassFeeAssignment = { fee_type_id: string; class_id: string; academic_period_id: string; total_eligible_students: number; assigned_count: number; already_assigned_count: number }
export type FinanceReportItem = { charge_id: string; student_id: string; registration_number: string | null; student_name: string; fee_type_id: string | null; fee_name: string; academic_year_id: string | null; academic_year_label: string | null; academic_period_id: string | null; period_name: string | null; class_id: string | null; class_name: string | null; currency: Currency; amount_due: string; amount_paid: string; amount_waived: string; amount_remaining: string; due_date: string | null; status: string }
export type FeeReportFilters = { years: Array<{ id: string; label: string }>; periods: Array<{ id: string; name: string; academic_year_id: string | null }>; classes: Array<{ id: string; name: string }>; fees: Array<{ id: string; name: string }> }
export type PayrollStaff = { id: string; first_name: string; last_name: string; staff_code: string | null; position: string; department: string | null }
export type PayrollDisbursement = { id: string; amount: string; currency: Currency; receipt_number: string; confirmed_at: string; reversed: number }
export type PayrollLine = { id: string; staff_profile_id: string; staff_code: string | null; first_name: string; last_name: string; position: string; net_amount: string; currency: Currency; amount_paid: string; amount_remaining: string; payment_status: 'A_PAYER' | 'PARTIELLEMENT_PAYE' | 'EN_ORDRE'; disbursements: PayrollDisbursement[] }
export type PayrollRun = { id: string; label: string; period_start: string; period_end: string; status: 'DRAFT' | 'PUBLISHED'; lines: PayrollLine[] }
export type CounterEntry = { id: string; original_payment_id: string; amount: string; currency: Currency; reason: string; recorded_by: string; recorded_at: string }

export function getBillingSummary(studentId: string): Promise<BillingSummary> {
  return apiRequest(`/billing/students/${encodeURIComponent(studentId)}/summary`, { authenticated: true })
}

export function createCharge(payload: { student_id: string; description: string; amount: string; currency: Currency; due_date?: string }) {
  return apiRequest<Charge>('/billing/charges', { method: 'POST', authenticated: true, body: JSON.stringify(payload) })
}

export function recordPayment(payload: { charge_id: string; amount: string; currency: Currency; idempotency_key: string; payment_method?: 'CASH' }) {
  return apiRequest<Payment>('/billing/payments', { method: 'POST', authenticated: true, body: JSON.stringify({ ...payload, payment_method: payload.payment_method ?? 'CASH' }) })
}

export function correctPayment(paymentId: string, reason: string) {
  return apiRequest<CounterEntry>(`/billing/payments/${encodeURIComponent(paymentId)}/correction`, { method: 'POST', authenticated: true, body: JSON.stringify({ reason }) })
}

export function grantFeeExemption(chargeId: string, reason: string) {
  return apiRequest<{ id: string; amount: string }>(`/billing/charges/${encodeURIComponent(chargeId)}/exemptions`, { method: 'POST', authenticated: true, body: JSON.stringify({ reason }) })
}

export function listFeeTypes(): Promise<FeeType[]> {
  return apiRequest('/billing/fee-types', { authenticated: true })
}

export function createFeeType(payload: { name: string; category: string; amount: string; currency: Currency; description?: string; academic_period_id?: string; applicability?: string; target_class_id?: string; due_date?: string }) {
  return apiRequest<FeeType>('/billing/fee-types', { method: 'POST', authenticated: true, body: JSON.stringify(payload) })
}

export function assignFeeTypeToClass(id: string, classId: string, academicPeriodId: string): Promise<ClassFeeAssignment> {
  return apiRequest<ClassFeeAssignment>(`/billing/fee-types/${encodeURIComponent(id)}/assign-class`, {
    method: 'POST', authenticated: true,
    body: JSON.stringify({ class_id: classId, academic_period_id: academicPeriodId }),
  })
}

export function downloadFeeReport(filters: { academic_year_id?: string; academic_period_id?: string; class_id?: string; fee_type_id?: string; status?: string; currency?: Currency; registration_number?: string }): Promise<Blob> {
  const query = new URLSearchParams()
  Object.entries(filters).forEach(([key, value]) => { if (value) query.set(key, value) })
  const suffix = query.toString()
  return apiRequestBlob(`/billing/report.pdf${suffix ? `?${suffix}` : ''}`, { authenticated: true })
}

export function getFeeReportFilters(): Promise<FeeReportFilters> {
  return apiRequest('/billing/report/filters', { authenticated: true })
}

export function listPayrollStaff(): Promise<PayrollStaff[]> {
  return apiRequest('/payroll/staff', { authenticated: true })
}

export function listPayrollRuns(): Promise<PayrollRun[]> {
  return apiRequest('/payroll/runs', { authenticated: true })
}

export function createPayrollRun(payload: { label: string; period_start: string; period_end: string; lines: Array<{ staff_profile_id: string; net_amount: string; currency: Currency }> }): Promise<PayrollRun> {
  return apiRequest('/payroll/runs', { method: 'POST', authenticated: true, body: JSON.stringify(payload) })
}

export function publishPayrollRun(runId: string): Promise<PayrollRun> {
  return apiRequest(`/payroll/runs/${encodeURIComponent(runId)}/publish`, { method: 'POST', authenticated: true })
}

export function updateDraftPayrollLine(lineId: string, payload: { net_amount: string; currency: Currency; reason: string }): Promise<PayrollRun> {
  return apiRequest(`/payroll/lines/${encodeURIComponent(lineId)}`, { method: 'PUT', authenticated: true, body: JSON.stringify(payload) })
}

export function confirmPayrollDisbursement(lineId: string, payload: { amount: string; currency: Currency; idempotency_key: string }): Promise<PayrollDisbursement> {
  return apiRequest(`/payroll/lines/${encodeURIComponent(lineId)}/disbursements`, { method: 'POST', authenticated: true, body: JSON.stringify(payload) })
}

export function correctPayrollDisbursement(disbursementId: string, reason: string): Promise<unknown> {
  return apiRequest(`/payroll/disbursements/${encodeURIComponent(disbursementId)}/correction`, { method: 'POST', authenticated: true, body: JSON.stringify({ reason }) })
}

export function downloadPayrollReport(runId: string): Promise<Blob> {
  return apiRequestBlob(`/payroll/runs/${encodeURIComponent(runId)}/report.pdf`, { authenticated: true })
}

export function downloadPayslip(runId: string, lineId: string): Promise<Blob> {
  return apiRequestBlob(`/payroll/runs/${encodeURIComponent(runId)}/lines/${encodeURIComponent(lineId)}/payslip.pdf`, { authenticated: true })
}

export function updateFeeTypeStatus(id: string, status: 'PUBLISHED' | 'ARCHIVED') {
  return apiRequest<FeeType>(`/billing/fee-types/${encodeURIComponent(id)}/${status === 'PUBLISHED' ? 'publish' : 'archive'}`, { method: 'POST', authenticated: true })
}

export function assignFeeType(id: string, studentId: string) {
  return apiRequest<FeeAssignment>(`/billing/fee-types/${encodeURIComponent(id)}/assign`, { method: 'POST', authenticated: true, body: JSON.stringify({ student_id: studentId }) })
}

export function downloadReceiptPdf(receiptNumber: string): Promise<Blob> {
  return apiRequestBlob(`/billing/receipts/${encodeURIComponent(receiptNumber)}/pdf`, { authenticated: true })
}
