import type { Charge, Payment } from './finance.service'

function cents(value: string): bigint | null {
  const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(String(value).trim())
  if (!match) return null
  return BigInt(match[1]) * 100n + BigInt((match[2] ?? '').padEnd(2, '0'))
}

function decimal(value: bigint): string {
  return (value / 100n).toString() + '.' + (value % 100n).toString().padStart(2, '0')
}

export function isPayableCharge(charge: Charge): boolean {
  return charge.status === 'OPEN' || charge.status === 'PARTIALLY_PAID'
}

export function remainingForCharge(charge: Charge, payments: Payment[]): string | null {
  const due = cents(charge.amount)
  if (due === null) return null
  let paid = 0n
  for (const payment of payments) {
    if (payment.charge_id !== charge.id || payment.status !== 'CONFIRMED' ||
        payment.receipt_status === 'REVERSED' || payment.receipt_status === 'AMENDED') continue
    if (payment.currency !== charge.currency) return null
    const amount = cents(payment.amount)
    if (amount === null) return null
    paid += amount
  }
  return decimal(due > paid ? due - paid : 0n)
}

export function isValidPaymentAmount(amount: string, remaining: string | null): boolean {
  const requested = cents(amount)
  const available = remaining === null ? null : cents(remaining)
  return requested !== null && available !== null && requested > 0n && requested <= available
}

export function chargeStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    OPEN: 'À payer', PARTIALLY_PAID: 'Partiellement payé', SETTLED: 'Payé',
    CANCELLED: 'Annulé', WRITTEN_OFF: 'Abandonné',
  }
  return labels[status] ?? status
}
