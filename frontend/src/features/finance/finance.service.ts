import { apiRequest, apiRequestBlob } from '../../shared/api/client'

export type Currency = 'USD' | 'CDF'
export type Charge = { id: string; student_id: string; description: string; amount: string; currency: Currency; due_date: string | null; status: string }
export type Payment = { id: string; charge_id: string; student_id: string; amount: string; currency: Currency; status: string; recorded_at: string; receipt_number: string; receipt_status: string }
export type PaymentPage = { items: Payment[]; total: number; limit: number; offset: number }
export type BillingSummary = { charges: Charge[]; payments: Payment[] }
export type FeeType = { id: string; name: string; description: string; category: string; amount: string; currency: Currency; academic_period_id: string | null; target_class_id: string | null; applicability: string; status: string; version: number; created_by: string; created_at: string; updated_at: string }
export type FeeAssignment = { id: string; fee_type_id: string; fee_type_version: number; student_id: string; academic_period_id: string | null; snapshot_class_id: string | null; charge_id: string; amount: string; currency: Currency; created_by: string; created_at: string }
export type CounterEntry = { id: string; original_payment_id: string; amount: string; currency: Currency; reason: string; recorded_by: string; recorded_at: string }
export type Arrear = { charge_id: string; student_id: string; description: string; currency: Currency; amount_due: string; amount_paid: string; amount_remaining: string; due_date: string | null; charge_status: string; overdue: boolean; class_id: string | null }
export type ArrearPage = { items: Arrear[]; total: number; limit: number; offset: number }
export type ArrearReminder = { id: string; charge_id: string; student_id: string; channel: string; recipient: string; notes: string | null; sent_at: string; sent_by: string }

export function getBillingSummary(studentId: string): Promise<BillingSummary> {
  return apiRequest(`/billing/students/${encodeURIComponent(studentId)}/summary`, { authenticated: true })
}

export function listPayments(filters: { studentId?: string; status?: string; receiptStatus?: string; recordedFrom?: string; recordedTo?: string; limit?: number; offset?: number } = {}): Promise<PaymentPage> {
  const query = new URLSearchParams()
  if (filters.studentId) query.set('student_id', filters.studentId)
  if (filters.status) query.set('status', filters.status)
  if (filters.receiptStatus) query.set('receipt_status', filters.receiptStatus)
  if (filters.recordedFrom) query.set('recorded_from', filters.recordedFrom)
  if (filters.recordedTo) query.set('recorded_to', filters.recordedTo)
  query.set('limit', String(filters.limit ?? 50))
  query.set('offset', String(filters.offset ?? 0))
  return apiRequest(`/billing/payments?${query.toString()}`, { authenticated: true })
}

export function createCharge(payload: { student_id: string; description: string; amount: string; currency: Currency; due_date?: string }) {
  return apiRequest<Charge>('/billing/charges', { method: 'POST', authenticated: true, body: JSON.stringify(payload) })
}

export function recordPayment(payload: { charge_id: string; amount: string; currency: Currency; idempotency_key: string }) {
  return apiRequest<Payment>('/billing/payments', { method: 'POST', authenticated: true, body: JSON.stringify(payload) })
}

export function correctPayment(paymentId: string, reason: string) {
  return apiRequest<CounterEntry>(`/billing/payments/${encodeURIComponent(paymentId)}/correction`, { method: 'POST', authenticated: true, body: JSON.stringify({ reason }) })
}

export function listFeeTypes(): Promise<FeeType[]> {
  return apiRequest('/billing/fee-types', { authenticated: true })
}

export function createFeeType(payload: { name: string; category: string; amount: string; currency: Currency; description?: string }) {
  return apiRequest<FeeType>('/billing/fee-types', { method: 'POST', authenticated: true, body: JSON.stringify(payload) })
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

export function listArrears(limit = 50, offset = 0): Promise<ArrearPage> {
  return apiRequest(`/billing/arrears?overdue_only=true&limit=${limit}&offset=${offset}`, { authenticated: true })
}

export function createArrearReminder(chargeId: string, payload: { channel: string; recipient: string; notes?: string }): Promise<ArrearReminder> {
  return apiRequest(`/billing/arrears/${encodeURIComponent(chargeId)}/reminders`, { method: 'POST', authenticated: true, body: JSON.stringify(payload) })
}

export function listArrearReminders(chargeId: string): Promise<ArrearReminder[]> {
  return apiRequest(`/billing/arrears/${encodeURIComponent(chargeId)}/reminders`, { authenticated: true })
}
