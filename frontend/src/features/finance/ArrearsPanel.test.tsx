// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ArrearsPanel from './ArrearsPanel'
import { createArrearReminder, listArrearReminders, listArrears } from './finance.service'

vi.mock('./finance.service', () => ({ listArrears: vi.fn(), createArrearReminder: vi.fn(), listArrearReminders: vi.fn() }))
;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const arrear = { charge_id: 'c1', student_id: 's1', description: 'Minerval', currency: 'USD' as const, amount_due: '120.00', amount_paid: '20.00', amount_remaining: '100.00', due_date: '2026-10-01', charge_status: 'PARTIAL', overdue: true, class_id: null }
let root: Root | undefined
let host: HTMLDivElement
async function flush() { await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)) }) }
function button(label: string) { return [...host.querySelectorAll('button')].find((item) => item.textContent?.trim() === label) }
function change(element: HTMLInputElement | HTMLSelectElement, value: string) {
  act(() => { Object.getOwnPropertyDescriptor(element.constructor.prototype, 'value')!.set!.call(element, value); element.dispatchEvent(new Event('change', { bubbles: true })) })
}

beforeEach(() => {
  vi.mocked(listArrears).mockResolvedValue({ items: [arrear], total: 1, limit: 50, offset: 0 })
  vi.mocked(listArrearReminders).mockResolvedValue([])
})
afterEach(() => { act(() => root?.unmount()); host?.remove(); root = undefined; vi.clearAllMocks() })

describe('ArrearsPanel', () => {
  it('shows the outstanding balance and records a manually completed follow-up', async () => {
    host = document.createElement('div'); document.body.append(host); root = createRoot(host)
    act(() => root?.render(createElement(ArrearsPanel, { students: [{ id: 's1', firstName: 'Marie', lastName: 'Kabila' }] as never })))
    await flush()
    expect(host.textContent).toContain('100,00\u00a0USD')
    expect(host.textContent).toContain('aucun SMS, e-mail ni courrier')
    act(() => button('Consigner')!.click())
    await flush()
    const inputs = host.querySelectorAll('input')
    change(inputs[0], 'Marie Kabila')
    const form = host.querySelector('form')!
    await act(async () => { form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })); await flush() })
    expect(createArrearReminder).toHaveBeenCalledWith('c1', { channel: 'PHONE', recipient: 'Marie Kabila', notes: undefined })
    expect(host.textContent).toContain('Relance consignée')
  })
})
