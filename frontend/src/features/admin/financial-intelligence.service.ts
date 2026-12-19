import { apiRequest } from '../../shared/api/client'

export type FinancialStatementRow = {
  external_reference?: string; amount: string; currency: string; transaction_date: string; description?: string
}
export type ReconciliationItem = {
  row_number: number; external_reference: string | null; amount: string; currency: string
  transaction_date: string; description: string | null; match_status: string
  matched_payment_id: string | null; match_reason: string
}
export type ReconciliationBatch = {
  id: string; source_name: string; row_count: number; matched_count: number
  unmatched_count: number; mismatch_count: number; created_at: string; items?: ReconciliationItem[]
}
export type FinancialIntelligenceSummary = {
  generated_at: string
  forecast_method: string
  forecast_is_bank_balance: boolean
  forecast_by_currency: Record<string, {
    historical_months: number; historical_months_with_activity: number
    historical_net_inflow: Record<string, number>; monthly_run_rate_estimate: number
    next_90_days_run_rate_estimate: number; confidence: string
  }>
  receivables_due_next_90_days: Array<{ currency: string; due_month: string; remaining: number; charge_count: number }>
  anomalies: { overpaid_charges: number; payment_currency_mismatches: number; confirmed_payments_without_receipt_number: number }
  limitations: string[]
}
export const getFinancialIntelligenceSummary = () =>
  apiRequest<FinancialIntelligenceSummary>('/finance-intelligence/summary', { authenticated: true })
export const listReconciliationBatches = () =>
  apiRequest<ReconciliationBatch[]>('/finance-intelligence/reconciliation/batches', { authenticated: true })
export const getReconciliationBatch = (id: string) =>
  apiRequest<ReconciliationBatch>(`/finance-intelligence/reconciliation/batches/${id}`, { authenticated: true })
export const importFinancialStatement = (sourceName: string, rows: FinancialStatementRow[]) =>
  apiRequest<ReconciliationBatch>('/finance-intelligence/reconciliation/import', {
    method: 'POST', body: JSON.stringify({ source_name: sourceName, rows }), authenticated: true,
  })
