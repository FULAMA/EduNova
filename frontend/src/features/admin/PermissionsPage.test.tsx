 // @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { CurrentUserContext } from '../auth/components/current-user.context'
import { listStaffDirectory, type StaffMember } from './staff.service'
import {
  createPermissionDelegation, getMyPermissions, getPermissionCatalog, listPermissionDelegations, setPermissionOverride,
} from './permissions.service'
import PermissionsPage from './PermissionsPage'

vi.mock('./staff.service', () => ({ listStaffDirectory: vi.fn() }))
vi.mock('./permissions.service', () => ({
  createPermissionDelegation: vi.fn(), getMyPermissions: vi.fn(),
  getPermissionCatalog: vi.fn(), listPermissionDelegations: vi.fn(),
  revokePermissionDelegation: vi.fn(), revokePermissionOverride: vi.fn(),
  setPermissionOverride: vi.fn(),
}))
;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const staff: StaffMember[] = [
  { membership_id: 'm1', user_id: 'user-1', tenant_id: 'tenant-1', role: 'DIRECTION',
    membership_status: 'ACTIVE', email: 'direction@example.test', account_status: 'ACTIVE',
    account_active: true, two_factor_enabled: false },
  { membership_id: 'm2', user_id: 'user-2', tenant_id: 'tenant-1', role: 'PROF',
    membership_status: 'ACTIVE', email: 'teacher@example.test', account_status: 'ACTIVE',
    account_active: true, two_factor_enabled: false },
]
const delegation = {
  id: 'delegation-1', grantor_user_id: 'user-1', grantee_user_id: 'user-2',
  permission_key: 'hr.directory.read', reason: 'Remplacement temporaire',
  created_at: '2026-12-15T10:00:00Z', expires_at: '2026-12-22T10:00:00Z', revoked_at: null,
}
const admin = {
  id: 'admin-user', email: 'admin@example.test', role: 'ADMIN',
  is_active: true, two_factor_enabled: true,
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
  act(() => root?.render(createElement(CurrentUserContext.Provider, { value: admin },
    createElement(PermissionsPage))))
  await flush()
}

beforeEach(() => {
  vi.mocked(listStaffDirectory).mockResolvedValue(staff)
  vi.mocked(getPermissionCatalog).mockResolvedValue([{ permission_key: 'hr.directory.read' }])
  vi.mocked(getMyPermissions).mockResolvedValue([])
  vi.mocked(listPermissionDelegations).mockResolvedValue([delegation])
  vi.mocked(createPermissionDelegation).mockResolvedValue(delegation)
  vi.mocked(setPermissionOverride).mockResolvedValue({ status: 'ok' })
})
afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  root = undefined
  vi.clearAllMocks()
})

describe('PermissionsPage', () => {
  it('keeps delegation and override expiry controls independent', async () => {
    await renderPage()
    const numberInputs = [...host.querySelectorAll('input[type="number"]')] as HTMLInputElement[]
    expect(numberInputs).toHaveLength(2)
    await act(async () => {
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!
      setter.call(numberInputs[1], '45')
      numberInputs[1].dispatchEvent(new Event('input', { bubbles: true }))
    })
    expect(numberInputs[0].value).toBe('7')
    expect(numberInputs[1].value).toBe('45')

    const delegationForm = [...host.querySelectorAll('form')].find((form) =>
      form.textContent?.includes('Durée (jours)'))!
    await act(async () => {
      delegationForm.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
    })
    expect(createPermissionDelegation).toHaveBeenCalledWith({
      grantee_user_id: 'user-1', permission_key: 'hr.directory.read',
      reason: '', expires_in_days: 7,
    })
    const overrideForm = [...host.querySelectorAll('form')].find((form) =>
      form.textContent?.includes('Expiration (jours)'))!
    await act(async () => {
      overrideForm.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
    })
    expect(setPermissionOverride).toHaveBeenCalledWith('user-1', {
      permission_key: 'hr.directory.read', effect: 'ALLOW', reason: '', expires_in_days: 45,
    })
  })

  it('shows staff email addresses instead of opaque user ID fragments in delegation history', async () => {
    await renderPage()
    expect(host.textContent).toContain('direction@example.test')
    expect(host.textContent).toContain('teacher@example.test')
    expect(host.textContent).not.toContain('De user-1 à user-2')
  })
})

