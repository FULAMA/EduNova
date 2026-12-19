import { describe, expect, it } from 'vitest'
import { chargeStatusLabel, isPayableCharge, isValidPaymentAmount, remainingForCharge } from './chargeBalance'
import type { Charge, Payment } from './finance.service'

const charge: Charge = { id: 'c', student_id: 's', description: 'Frais', amount: '100.10',
  currency: 'USD', due_date: null, status: 'PARTIALLY_PAID' }
const payment = (amount: string, status = 'CONFIRMED', receipt_status = 'ISSUED'): Payment => ({
  id: amount, charge_id: 'c', student_id: 's', amount, currency: 'USD', status,
  receipt_status, receipt_number: 'R', recorded_at: '',
})

describe('charge balances', () => {
  it('includes partial charges and subtracts only confirmed, unreversed payments', () => {
    expect(isPayableCharge(charge)).toBe(true)
    expect(isPayableCharge({ ...charge, status: 'SETTLED' })).toBe(false)
    expect(remainingForCharge(charge, [payment('20.05'), payment('10.05'), payment('5', 'CORRECTED'),
      payment('2', 'CONFIRMED', 'REVERSED')])).toBe('70.00')
  })
  it('validates amounts exactly to the cent', () => {
    expect(isValidPaymentAmount('0.10', '0.10')).toBe(true)
    expect(isValidPaymentAmount('0.11', '0.10')).toBe(false)
    expect(isValidPaymentAmount('1.001', '2.00')).toBe(false)
    expect(isValidPaymentAmount('1', null)).toBe(false)
    expect(chargeStatusLabel('SETTLED')).toBe('Payé')
  })
})
