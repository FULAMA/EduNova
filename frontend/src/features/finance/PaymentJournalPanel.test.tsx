// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { listPayments, type Payment } from './finance.service'
import PaymentJournalPanel from './PaymentJournalPanel'

vi.mock('./finance.service', () => ({ listPayments: vi.fn(), downloadReceiptPdf: vi.fn() }))
vi.mock('../../shared/utils/download', () => ({ saveBlob: vi.fn() }))

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const payment = {
  id: 'p1', charge_id: 'c1', student_id: 's1', amount: '40.00', currency: 'USD', status: 'RECORDED',
  recorded_at: '2026-10-20T12:00:00Z', receipt_number: 'R-001', receipt_status: 'ISSUED',
} as Payment
let root: Root | undefined
let host: HTMLDivElement

async function flush() {
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)) })
}

function change(element: HTMLInputElement | HTMLSelectElement, value: string) {
  const prototype = element instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype
  act(() => {
    Object.getOwnPropertyDescriptor(prototype, 'value')!.set!.call(element, value)
    element.dispatchEvent(new Event(element instanceof HTMLSelectElement ? 'change' : 'input', { bubbles: true }))
  })
}

beforeEach(() => {
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
  vi.mocked(listPayments).mockResolvedValue({ items: [payment], total: 1, limit: 50, offset: 0 })
})

afterEach(() => {
  act(() => root?.unmount())
  host.remove()
  root = undefined
  vi.clearAllMocks()
})

describe('PaymentJournalPanel', () => {
  it('loads the tenant journal and displays receipts without combining currencies', async () => {
    act(() => root?.render(createElement(PaymentJournalPanel, { students: [{ id: 's1', firstName: 'Marie', lastName: 'Kabila' } as never] })))
    await flush()

    expect(listPayments).toHaveBeenCalledWith({ studentId: '', receiptStatus: '', recordedFrom: '', recordedTo: '', limit: 50, offset: 0 })
    expect(host.textContent).toContain('Marie Kabila')
    expect(host.textContent).toContain('40,00\u00a0USD')
    expect(host.textContent).toContain('R-001')
  })

  it('applies the selected student and date range through server filters', async () => {
    act(() => root?.render(createElement(PaymentJournalPanel, { students: [{ id: 's1', firstName: 'Marie', lastName: 'Kabila' } as never] })))
    await flush()
    const selects = host.querySelectorAll('select')
    const dates = host.querySelectorAll('input[type="date"]')
    change(selects[0], 's1')
    change(dates[0] as HTMLInputElement, '2026-10-01')
    change(dates[1] as HTMLInputElement, '2026-10-31')
    await act(async () => { (host.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })) })
    await flush()

    expect(listPayments).toHaveBeenLastCalledWith({ studentId: 's1', receiptStatus: '', recordedFrom: '2026-10-01', recordedTo: '2026-10-31', limit: 50, offset: 0 })
  })
})
