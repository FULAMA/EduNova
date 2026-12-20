// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { listAcademicClasses } from '../classes/classes.service'
import { listAcademicPeriods } from '../academic-catalogues/academic-catalogue.service'
import FeeCatalogPanel from './FeeCatalogPanel'
import { assignFeeTypeToClass, createFeeType, listFeeTypes, updateFeeTypeStatus, type FeeType } from './finance.service'

vi.mock('./finance.service', () => ({
  listFeeTypes: vi.fn(),
  createFeeType: vi.fn(),
  updateFeeTypeStatus: vi.fn(),
  assignFeeTypeToClass: vi.fn(),
}))
vi.mock('../classes/classes.service', () => ({ listAcademicClasses: vi.fn() }))
vi.mock('../academic-catalogues/academic-catalogue.service', () => ({ listAcademicPeriods: vi.fn() }))

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const published = {
  id: 'f1', name: 'Minerval', category: 'Scolaire', amount: '100.00', currency: 'USD', status: 'PUBLISHED',
  target_class_id: 'c1', academic_period_id: 'p1',
} as unknown as FeeType

let root: Root | undefined
let host: HTMLDivElement

async function flush() {
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)) })
}

async function renderPanel(props: { canManage: boolean; onAssigned?: (id: string) => void }) {
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
  act(() => { root?.render(createElement(FeeCatalogPanel, props)) })
  await flush()
}

function button(label: string): HTMLButtonElement | undefined {
  return [...host.querySelectorAll('button')].find((item) => item.textContent?.trim() === label)
}

function setValue(input: HTMLInputElement, value: string) {
  act(() => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(input, value)
    input.dispatchEvent(new Event('input', { bubbles: true }))
  })
}

beforeEach(() => {
  vi.mocked(listFeeTypes).mockResolvedValue([published])
  vi.mocked(listAcademicClasses).mockResolvedValue([{ id: 'c1', name: '6e primaire', active: true }])
  vi.mocked(listAcademicPeriods).mockResolvedValue([{ id: 'p1', name: 'Trimestre 1' } as never])
})

afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  root = undefined
  vi.clearAllMocks()
})

describe('FeeCatalogPanel', () => {
  it('is read-only for roles that cannot manage the catalogue', async () => {
    await renderPanel({ canManage: false })

    expect(host.textContent).toContain('Minerval')
    expect(host.textContent).toContain('100,00\u00a0USD')
    expect(host.querySelector('form')).toBeNull()
    expect(button('Attribuer')).toBeUndefined()
    expect(button('Archiver')).toBeUndefined()
    expect(listAcademicClasses).not.toHaveBeenCalled()
  })

  it('asks for confirmation before assigning the fee to every active student in the class', async () => {
    vi.mocked(assignFeeTypeToClass).mockResolvedValue({ class_id: 'c1', assigned_count: 5, already_assigned_count: 2 } as never)
    const onAssigned = vi.fn()
    await renderPanel({ canManage: true, onAssigned })

    act(() => button('Attribuer la classe')!.click())

    expect(assignFeeTypeToClass).not.toHaveBeenCalled()
    expect(host.textContent).toContain('Attribuer à toute la classe ?')

    await act(async () => button('Confirmer')!.click())
    await flush()

    expect(assignFeeTypeToClass).toHaveBeenCalledWith('f1', 'c1', 'p1')
    expect(onAssigned).toHaveBeenCalledWith('c1')
    expect(host.textContent).toContain('5 frais attribué(s)')
  })

  it('creates, publishes and assigns the configured fee in one guided action', async () => {
    vi.mocked(createFeeType).mockResolvedValue({ id: 'new-fee', name: 'Minerval' } as never)
    vi.mocked(updateFeeTypeStatus).mockResolvedValue(published)
    vi.mocked(assignFeeTypeToClass).mockResolvedValue({ class_id: 'c1', assigned_count: 5, already_assigned_count: 0 } as never)
    const onAssigned = vi.fn()
    await renderPanel({ canManage: true, onAssigned })

    const form = host.querySelector('form[aria-label="Créer un frais pour une classe"]') as HTMLFormElement
    const inputs = [...form.querySelectorAll('input')]
    setValue(inputs[0], 'Minerval')
    setValue(inputs[1], 'Scolaire')
    setValue(inputs[2], '100')
    setValue(inputs[3], '2027-01-15')
    act(() => { form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })) })
    await flush()

    expect(createFeeType).toHaveBeenCalledWith(expect.objectContaining({
      academic_period_id: 'p1', applicability: 'CLASS', target_class_id: 'c1', due_date: '2027-01-15',
    }))
    expect(updateFeeTypeStatus).toHaveBeenCalledWith('new-fee', 'PUBLISHED')
    expect(assignFeeTypeToClass).toHaveBeenCalledWith('new-fee', 'c1', 'p1')
    expect(onAssigned).toHaveBeenCalledWith('c1')
  })
})
