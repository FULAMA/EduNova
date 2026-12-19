 // @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import {
  listMySecretariatWorkItems, listSecretariatNotifications, markSecretariatNotificationRead,
  updateSecretariatWorkStatus,
} from './secretariat.service'
import MySecretariatWorkPage from './MySecretariatWorkPage'

vi.mock('./secretariat.service', () => ({
  listMySecretariatWorkItems: vi.fn(),
  listSecretariatNotifications: vi.fn(),
  markSecretariatNotificationRead: vi.fn(),
  updateSecretariatWorkStatus: vi.fn(),
}))
;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const item = {
  request_id: 'request-1', document_type: 'ENROLLMENT_CERTIFICATE', request_status: 'PENDING',
  requested_at: '2026-12-15T10:00:00Z', purpose: 'Inscription année scolaire',
  student_first_name: 'Junior', student_last_name: 'Mbuyi', work_item_id: 'work-1',
  assigned_to: 'user-1', assigned_by: 'user-2', assigned_at: '2026-12-15T10:00:00Z',
  due_at: '2099-12-20T10:00:00Z', work_status: 'OPEN' as const, notes: 'Vérifier le dossier',
  assigned_email: 'agent@example.test', assigned_by_email: 'direction@example.test',
}
const notification = {
  id: 'notification-1', request_id: 'request-1', title: 'Nouveau dossier',
  body: 'Un dossier vous a été affecté.', created_at: '2026-12-15T10:00:00Z', read_at: null,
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
  act(() => root?.render(createElement(MySecretariatWorkPage)))
  await flush()
}

beforeEach(() => {
  vi.mocked(listMySecretariatWorkItems).mockResolvedValue([item])
  vi.mocked(listSecretariatNotifications).mockResolvedValue([notification])
  vi.mocked(updateSecretariatWorkStatus).mockResolvedValue({ ...item, work_status: 'IN_PROGRESS' })
  vi.mocked(markSecretariatNotificationRead).mockResolvedValue({ status: 'read' })
})

afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  root = undefined
  vi.clearAllMocks()
})

describe('MySecretariatWorkPage', () => {
  it('loads personal work, task indicators and unread notifications', async () => {
    await renderPage()
    expect(listMySecretariatWorkItems).toHaveBeenCalledOnce()
    expect(host.textContent).toContain('Junior Mbuyi')
    expect(host.textContent).toContain('Dossiers affectés')
    expect(host.textContent).toContain('1 non lue')
    expect(host.textContent).toContain("Attestation d'inscription")
  })

  it('filters personal work by search term', async () => {
    await renderPage()
    const search = host.querySelector('input[type="search"]') as HTMLInputElement
    await act(async () => {
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!
      setter.call(search, 'élève absent')
      search.dispatchEvent(new Event('input', { bubbles: true }))
    })
    expect(host.textContent).toContain('Aucun dossier ne correspond')
    expect(host.querySelectorAll('.my-secretariat-work__panel')[0].querySelector('.my-secretariat-work__list article')).toBeNull()
  })

  it('starts an open task and sends the expected transition', async () => {
    await renderPage()
    const action = [...host.querySelectorAll('button')].find((button) => button.textContent?.includes('Démarrer le traitement'))
    await act(async () => action?.click())
    expect(updateSecretariatWorkStatus).toHaveBeenCalledWith('request-1', 'IN_PROGRESS')
  })

  it('does not offer closure before the source request is issued or rejected', async () => {
    vi.mocked(listMySecretariatWorkItems).mockResolvedValue([{ ...item, work_status: 'IN_PROGRESS' }])
    await renderPage()
    expect(host.textContent).toContain('Clôture disponible après émission ou rejet')
    expect([...host.querySelectorAll('button')].some((button) => button.textContent?.includes('Clôturer le suivi'))).toBe(false)
  })

  it('marks an unread notification as read', async () => {
    await renderPage()
    const action = [...host.querySelectorAll('button')].find((button) => button.textContent?.includes('Marquer comme lue'))
    await act(async () => action?.click())
    expect(markSecretariatNotificationRead).toHaveBeenCalledWith('notification-1')
  })
})

