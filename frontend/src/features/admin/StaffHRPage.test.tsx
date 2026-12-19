 // @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { listStaffDirectory, type StaffMember } from './staff.service'
import {
  listHRProfiles, listHRInvitations, listHRLeaves, listHRContracts, listHRAssignments,
} from './staff-hr.service'
import StaffHRPage from './StaffHRPage'

vi.mock('./staff.service', () => ({ listStaffDirectory: vi.fn() }))
vi.mock('./staff-hr.service', () => ({
  createHRAssignment: vi.fn(), createHRContract: vi.fn(), createHRInvitation: vi.fn(),
  decideHRLeave: vi.fn(), listHRInvitations: vi.fn(), listHRLeaves: vi.fn(),
  listHRProfiles: vi.fn(), listHRContracts: vi.fn(), listHRAssignments: vi.fn(),
  revokeHRInvitation: vi.fn(), saveHRProfile: vi.fn(),
}))
;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const members: StaffMember[] = [
  { membership_id: 'm1', user_id: 'user-1', tenant_id: 'tenant-1', role: 'PROF',
    membership_status: 'ACTIVE', email: 'one@example.test', account_status: 'ACTIVE',
    account_active: true, two_factor_enabled: false },
  { membership_id: 'm2', user_id: 'user-2', tenant_id: 'tenant-1', role: 'PROF',
    membership_status: 'ACTIVE', email: 'two@example.test', account_status: 'ACTIVE',
    account_active: true, two_factor_enabled: false },
]
const profile = {
  id: 'profile-1', user_id: 'user-1', email: 'one@example.test', first_name: 'Aline',
  last_name: 'Kabila', professional_phone: null, staff_code: 'P-001', position: 'Enseignante',
  department: null, hire_date: null, employment_status: 'ACTIVE',
}
const contract = {
  id: 'contract-1', contract_type: 'FIXED_TERM', reference: 'CDD-001',
  start_date: '2026-09-01', end_date: null, status: 'DRAFT', notes: null,
}

let root: Root | undefined
let host: HTMLDivElement
async function flush() {
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)) })
}
async function renderPage() {
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
  act(() => root?.render(createElement(StaffHRPage)))
  await flush()
}

beforeEach(() => {
  vi.mocked(listStaffDirectory).mockResolvedValue(members)
  vi.mocked(listHRProfiles).mockResolvedValue([profile])
  vi.mocked(listHRInvitations).mockResolvedValue([])
  vi.mocked(listHRLeaves).mockResolvedValue([])
  vi.mocked(listHRContracts).mockResolvedValue([contract])
  vi.mocked(listHRAssignments).mockResolvedValue([])
})
afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  root = undefined
  vi.clearAllMocks()
})

describe('StaffHRPage', () => {
  it('loads staff records and the selected member HR history', async () => {
    await renderPage()
    expect(listStaffDirectory).toHaveBeenCalled()
    expect(host.textContent).toContain('one@example.test')
    expect(host.textContent).toContain('CDD-001')
    expect(host.textContent).toContain('Comprendre le cycle de gestion du personnel')
    expect(host.textContent).toContain('Le contrat est créé en brouillon')
    expect(host.textContent).toContain('Transmettez le jeton d’invitation par un canal sûr')
    expect(listHRContracts).toHaveBeenCalledWith('profile-1')
  })

  it('clears the previous member history when selecting a member without an HR profile', async () => {
    await renderPage()
    const accountSelect = [...host.querySelectorAll('select')].find((element) =>
      element.closest('label')?.textContent?.includes('Compte rattaché')) as HTMLSelectElement
    await act(async () => {
      const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value')!.set!
      setter.call(accountSelect, 'user-2')
      accountSelect.dispatchEvent(new Event('change', { bubbles: true }))
    })
    await flush()
    expect(host.textContent).not.toContain('CDD-001')
    expect(listHRContracts).toHaveBeenCalledTimes(1)
    expect(host.textContent).toContain('Dossier professionnel')
  })

  it('does not repeatedly reload HR data when the selected profile changes', async () => {
    await renderPage()
    expect(listHRProfiles).toHaveBeenCalledTimes(1)
    expect(listHRInvitations).toHaveBeenCalledTimes(1)
  })
})


