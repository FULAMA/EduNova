// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import {
  createPortalDocumentRequest,
  listPortalDocumentRequests,
} from '../services/school-document-requests.service'
import { PortalDocumentRequests } from './PortalDocumentRequests'

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true
vi.mock('../services/school-document-requests.service', () => ({
  createPortalDocumentRequest: vi.fn(),
  downloadPortalDocumentRequest: vi.fn(),
  listPortalDocumentRequests: vi.fn(),
  listSchoolDocumentRequests: vi.fn(),
}))

const mockCreate = vi.mocked(createPortalDocumentRequest)
const mockList = vi.mocked(listPortalDocumentRequests)
let root: Root
let host: HTMLDivElement

const request = {
  id: 'request-1', tenant_id: 'tenant-1', student_id: 'student-1',
  requester_user_id: 'parent-1', requester_role: 'PARENT' as const,
  document_type: 'ENROLLMENT_CERTIFICATE' as const, purpose: null,
  status: 'PENDING' as const, created_at: '2026-12-15T10:00:00Z',
  reviewed_by: null, reviewed_at: null, decision_reason: null, issued_document_id: null,
  student_first_name: 'Junior', student_last_name: 'Mbuyi',
}

describe('PortalDocumentRequests', () => {
  beforeEach(async () => {
    mockList.mockResolvedValue([])
    mockCreate.mockResolvedValue(request)
    host = document.createElement('div')
    document.body.append(host)
    root = createRoot(host)
    await act(async () => {
      root.render(createElement(PortalDocumentRequests, { audience: 'parent', studentId: 'student-1' }))
      await new Promise((resolve) => setTimeout(resolve, 10))
    })
  })

  afterEach(() => {
    act(() => root?.unmount())
    host?.remove()
    vi.resetAllMocks()
  })

  it('submits a document request for the selected child and displays confirmation', async () => {
    const purpose = host.querySelector('textarea')
    await act(async () => {
      if (purpose) {
        const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value')?.set
        setter?.call(purpose, 'Dossier administratif')
        purpose.dispatchEvent(new Event('input', { bubbles: true }))
      }
    })
    const form = host.querySelector('form')
    await act(async () => {
      form?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
      await new Promise((resolve) => setTimeout(resolve, 10))
    })
    expect(mockCreate).toHaveBeenCalledWith('parent', 'student-1', 'ENROLLMENT_CERTIFICATE', 'Dossier administratif')
    expect(host.textContent).toContain('Votre demande a été transmise')
  })
})
