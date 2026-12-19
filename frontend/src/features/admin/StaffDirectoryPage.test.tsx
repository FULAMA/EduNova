// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { listStaffDirectory, type StaffMember } from './staff.service'
import StaffDirectoryPage from './StaffDirectoryPage'

vi.mock('./staff.service', () => ({ listStaffDirectory: vi.fn() }))
;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const member: StaffMember = {
  membership_id: 'membership-1',
  user_id: 'user-1',
  tenant_id: 'tenant-1',
  role: 'PROF',
  membership_status: 'ACTIVE',
  email: 'teacher@example.test',
  account_status: 'ACTIVE',
  account_active: true,
  two_factor_enabled: true,
}

let root: Root | undefined
let host: HTMLDivElement

async function flush() {
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)) })
}

beforeEach(() => vi.mocked(listStaffDirectory).mockResolvedValue([member]))
afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  root = undefined
  vi.clearAllMocks()
})

describe('StaffDirectoryPage', () => {
  it('loads and displays tenant staff access and security posture', async () => {
    host = document.createElement('div')
    document.body.append(host)
    root = createRoot(host)
    act(() => root?.render(createElement(StaffDirectoryPage)))
    await flush()

    expect(listStaffDirectory).toHaveBeenCalledWith({ limit: 25, offset: 0 })
    expect(host.textContent).toContain('teacher@example.test')
    expect(host.textContent).toContain('Enseignant')
    expect(host.textContent).toContain('2FA activée')
    expect(host.textContent).toContain('Personnel et accès')
  })
})
