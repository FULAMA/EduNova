// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { CurrentUserContext } from '../auth/components/current-user.context'
import type { AuthenticatedUser } from '../auth/services/auth.service'
import {
  decideSchoolDocumentRequest,
  issueSchoolDocumentRequest,
  listAdminDocumentRequestQueue,
  type SchoolDocumentRequest,
} from '../students/services/school-document-requests.service'
import DocumentRequestInboxPage from './DocumentRequestInboxPage'

vi.mock('../students/services/school-document-requests.service', () => ({
  decideSchoolDocumentRequest: vi.fn(),
  issueSchoolDocumentRequest: vi.fn(),
  listAdminDocumentRequestQueue: vi.fn(),
}))

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const user: AuthenticatedUser = {
  id: 'admin-1', email: 'admin@example.test', role: 'ADMIN', is_active: true, two_factor_enabled: false,
}
const request: SchoolDocumentRequest = {
  id: 'request-1', tenant_id: 'tenant-1', student_id: 'student-1',
  requester_user_id: 'parent-1', requester_role: 'PARENT',
  document_type: 'ENROLLMENT_CERTIFICATE', purpose: 'Dossier administratif',
  status: 'PENDING', created_at: '2026-12-15T10:00:00Z', reviewed_by: null,
  reviewed_at: null, decision_reason: null, issued_document_id: null,
  student_first_name: 'Junior', student_last_name: 'Mbuyi',
  requester_email: 'parent@example.test',
}

let root: Root | undefined
let host: HTMLDivElement

async function flush() {
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)) })
}
function button(label: string) {
  return [...host.querySelectorAll('button')].find((item) => item.textContent?.trim() === label)
}
async function renderPage() {
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
  act(() => root?.render(createElement(
    CurrentUserContext.Provider, { value: user }, createElement(DocumentRequestInboxPage),
  )))
  await flush()
}

beforeEach(() => {
  vi.mocked(listAdminDocumentRequestQueue).mockResolvedValue([request])
  vi.mocked(decideSchoolDocumentRequest).mockResolvedValue({ ...request, status: 'APPROVED' })
  vi.mocked(issueSchoolDocumentRequest).mockResolvedValue({ ...request, status: 'ISSUED' })
})
afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  root = undefined
  vi.clearAllMocks()
})

describe('DocumentRequestInboxPage', () => {
  it('loads the administrative queue and renders student, requester and document details', async () => {
    await renderPage()
    expect(listAdminDocumentRequestQueue).toHaveBeenCalledWith({ limit: 25, offset: 0 })
    expect(host.textContent).toContain('Junior Mbuyi')
    expect(host.textContent).toContain('Attestation d\'inscription')
    expect(host.textContent).toContain('parent@example.test')
    expect(host.textContent).toContain('En attente')
  })

  it('submits server-side filters and resets pagination', async () => {
    await renderPage()
    const search = host.querySelector('input[placeholder*="Nom de l\'élève"]') as HTMLInputElement
    act(() => {
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!
      setter.call(search, 'Junior')
      search.dispatchEvent(new Event('input', { bubbles: true }))
    })
    await act(async () => host.querySelector('form')!.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })))
    await flush()
    expect(listAdminDocumentRequestQueue).toHaveBeenLastCalledWith({
      status: '', documentType: '', search: 'Junior', createdFrom: '', createdTo: '', limit: 25, offset: 0,
    })
  })

  it('approves a pending request through the protected workflow service', async () => {
    await renderPage()
    await act(async () => button('Approuver')!.click())
    await flush()
    expect(decideSchoolDocumentRequest).toHaveBeenCalledWith('request-1', 'APPROVED', undefined)
    expect(host.textContent).toContain('Demande approuvée')
  })
})
