// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import {
  decideSchoolDocumentRequest,
  issueSchoolDocumentRequest,
  listSchoolDocumentRequests,
} from '../services/school-document-requests.service'
import { SchoolDocumentRequestsPanel } from './SchoolDocumentRequestsPanel'

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true
vi.mock('../services/school-document-requests.service', () => ({
  decideSchoolDocumentRequest: vi.fn(),
  issueSchoolDocumentRequest: vi.fn(),
  listSchoolDocumentRequests: vi.fn(),
}))

const mockList = vi.mocked(listSchoolDocumentRequests)
const mockDecide = vi.mocked(decideSchoolDocumentRequest)
const mockIssue = vi.mocked(issueSchoolDocumentRequest)
let root: Root
let host: HTMLDivElement

const request = {
  id: 'request-1', tenant_id: 'tenant-1', student_id: 'student-1',
  requester_user_id: 'parent-1', requester_role: 'PARENT' as const,
  document_type: 'ENROLLMENT_CERTIFICATE' as const, purpose: 'Dossier administratif',
  status: 'PENDING' as const, created_at: '2026-12-15T10:00:00Z',
  reviewed_by: null, reviewed_at: null, decision_reason: null, issued_document_id: null,
  student_first_name: 'Junior', student_last_name: 'Mbuyi',
}

async function settle() {
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 10)) })
}

describe('SchoolDocumentRequestsPanel', () => {
  beforeEach(async () => {
    mockList.mockResolvedValue([request])
    mockDecide.mockResolvedValue({ ...request, status: 'APPROVED' })
    mockIssue.mockResolvedValue({ ...request, status: 'ISSUED', issued_document_id: 'doc-1' })
    host = document.createElement('div')
    document.body.append(host)
    root = createRoot(host)
    await act(async () => {
      root.render(createElement(SchoolDocumentRequestsPanel, { studentId: 'student-1' }))
      await new Promise((resolve) => setTimeout(resolve, 10))
    })
  })

  afterEach(() => {
    act(() => root?.unmount())
    host?.remove()
    vi.resetAllMocks()
  })

  it('loads requests and allows approval', async () => {
    await settle()
    expect(host.textContent).toContain('Demandes de documents')
    expect(host.textContent).toContain('En attente')
    const approve = [...host.querySelectorAll('button')].find((button) => button.textContent === 'Approuver')
    await act(async () => {
      approve?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
      await new Promise((resolve) => setTimeout(resolve, 10))
    })
    expect(mockDecide).toHaveBeenCalledWith('request-1', 'APPROVED', undefined)
    expect(host.textContent).toContain('Demande approuvée')
  })
})
