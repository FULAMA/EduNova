// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { listStaffDirectory } from './staff.service'
import {
  assignSecretariatRequest, listSecretariatNotifications, listSecretariatWorkItems,
  markSecretariatNotificationRead, updateSecretariatWorkStatus,
} from './secretariat.service'
import SecretariatWorkflowPage from './SecretariatWorkflowPage'

vi.mock('./staff.service', () => ({ listStaffDirectory: vi.fn() }))
vi.mock('./secretariat.service', () => ({
  assignSecretariatRequest: vi.fn(),
  listSecretariatNotifications: vi.fn(),
  listSecretariatWorkItems: vi.fn(),
  markSecretariatNotificationRead: vi.fn(),
  updateSecretariatWorkStatus: vi.fn(),
}))
;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const workItem = {
  request_id: 'request-1', document_type: 'ENROLLMENT_CERTIFICATE', request_status: 'PENDING',
  requested_at: '2026-12-15T10:00:00Z', purpose: null, student_first_name: 'Junior',
  student_last_name: 'Mbuyi', work_item_id: null, assigned_to: null, assigned_by: null,
  assigned_at: null, due_at: null, work_status: null, notes: null,
  assigned_email: null, assigned_by_email: null,
}
const member = {
  membership_id: 'membership-1', user_id: 'user-1', tenant_id: 'tenant-1', role: 'PROF' as const,
  membership_status: 'ACTIVE' as const, email: 'teacher@example.test', account_status: 'ACTIVE' as const,
  account_active: true, two_factor_enabled: false,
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
  act(() => root?.render(createElement(SecretariatWorkflowPage)))
  await flush()
}

beforeEach(() => {
  vi.mocked(listSecretariatWorkItems).mockResolvedValue([workItem])
  vi.mocked(listStaffDirectory).mockResolvedValue([member])
  vi.mocked(listSecretariatNotifications).mockResolvedValue([])
  vi.mocked(assignSecretariatRequest).mockResolvedValue({ ...workItem, work_item_id: 'work-1', work_status: 'OPEN' })
  vi.mocked(updateSecretariatWorkStatus).mockResolvedValue({ ...workItem, work_item_id: 'work-1', work_status: 'IN_PROGRESS' })
  vi.mocked(markSecretariatNotificationRead).mockResolvedValue({ status: 'read' })
})
afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  root = undefined
  vi.clearAllMocks()
})

describe('SecretariatWorkflowPage', () => {
  it('loads the queue and only offers active staff for assignment', async () => {
    await renderPage()
    expect(listSecretariatWorkItems).toHaveBeenCalledOnce()
    expect(listStaffDirectory).toHaveBeenCalledWith({ limit: 100, status: 'ACTIVE' })
    expect(host.textContent).toContain('Junior Mbuyi')
    expect(host.textContent).toContain("Attestation d'inscription")
    expect(host.querySelector('details.secretariat-workflow__assignment')?.hasAttribute('open')).toBe(false)
  })

  it('filters the queue by student name', async () => {
    await renderPage()
    const search = host.querySelector('input[type="search"]') as HTMLInputElement
    await act(async () => {
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!
      setter.call(search, 'inconnu')
      search.dispatchEvent(new Event('input', { bubbles: true }))
    })
    expect(host.textContent).toContain('Aucun dossier ne correspond')
    expect(host.querySelector('.secretariat-workflow__list')).toBeNull()
  })

  it('opens the assignment panel from the relevant queue item', async () => {
    await renderPage()
    const action = [...host.querySelectorAll('button')].find((button) => button.textContent?.includes('Affecter / modifier'))
    await act(async () => action?.click())
    expect(host.querySelector('details.secretariat-workflow__assignment')?.hasAttribute('open')).toBe(true)
    await flush()
    expect((host.querySelectorAll('select')[1] as HTMLSelectElement).value).toBe('request-1')
  })
})
