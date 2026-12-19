import type { DashboardResourceState } from './dashboard-resource.types'

export type Currency = 'USD' | 'CDF'

export type CurrencyAmount = {
  currency: Currency
  amount: string | number
}

export type RecoveryRate = {
  currency: Currency
  rate_percent: string | number | null
}

export type ClassHeadcount = {
  class_id: string
  class_name: string
  active_students: number
}

export type ClassFinancialSituation = {
  class_id: string | null
  class_name: string
  expected: CurrencyAmount[]
  paid: CurrencyAmount[]
  remaining: CurrencyAmount[]
}

export type DashboardInsights = {
  as_of_date: string
  unassigned_students: number | null
  multiple_class_students: number | null
  overdue_charges: number | null
  overdue_amounts: CurrencyAmount[]
  reference_year_status?: string | null
  reference_year_in_progress?: boolean | null
}

export type DirectionDashboardData = {
  active_students: number | null
  academic_available?: boolean
  finance_available?: boolean
  academic_year_label?: string | null
  insights?: DashboardInsights | null
  headcount_by_class: ClassHeadcount[]
  expected_amounts: CurrencyAmount[]
  paid_amounts: CurrencyAmount[]
  remaining_amounts: CurrencyAmount[]
  recovery_rates: RecoveryRate[]
  financial_by_class: ClassFinancialSituation[]
}

export type DashboardMetric = {
  icon?: 'students' | 'classes' | 'finance' | 'chart'
  label: string
  value: string
  description: string
}

export type DashboardSummary = {
  students: DashboardMetric
  classes: DashboardMetric
  teachers: DashboardMetric
  attendance: DashboardMetric
}

export type DashboardSummaryState =
  DashboardResourceState<DashboardSummary>
