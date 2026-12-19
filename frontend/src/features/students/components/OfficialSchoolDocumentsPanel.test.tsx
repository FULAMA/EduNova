// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import {
  issueOfficialSchoolDocument, listOfficialSchoolDocuments,
} from '../services/issued-school-documents.service'
import { OfficialSchoolDocumentsPanel } from './OfficialSchoolDocumentsPanel'

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true
vi.mock('../services/issued-school-documents.service', () => ({
  downloadOfficialSchoolDocument: vi.fn(),
  issueOfficialSchoolDocument: vi.fn(),
  listOfficialSchoolDocuments: vi.fn(),
}))

const mockList = vi.mocked(listOfficialSchoolDocuments)
const mockIssue = vi.mocked(issueOfficialSchoolDocument)
let root: Root
let host: HTMLDivElement

const issued = {
  id: 'doc-1', student_id: 'student-1', document_type: 'ENROLLMENT_CERTIFICATE' as const,
  document_number: 'AI-2026-2027-00001', issued_at: '2026-12-15T10:00:00Z',
  pdf_sha256: 'a'.repeat(64), template_version: '1',
}

async function settle() {
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 10)) })
}

describe('OfficialSchoolDocumentsPanel', () => {
  beforeEach(async () => {
    mockList.mockResolvedValue([issued])
    mockIssue.mockResolvedValue(issued)
    host = document.createElement('div')
    document.body.append(host)
    root = createRoot(host)
    await act(async () => {
      root.render(createElement(OfficialSchoolDocumentsPanel, { studentId: 'student-1' }))
      await new Promise((resolve) => setTimeout(resolve, 10))
    })
  })

  afterEach(() => {
    act(() => root?.unmount())
    host?.remove()
    vi.resetAllMocks()
  })

  it('shows the official document register and immutable document number', async () => {
    await settle()
    expect(host.textContent).toContain('Documents officiels')
    expect(host.textContent).toContain('AI-2026-2027-00001')
    expect(mockList).toHaveBeenCalledWith('student-1')
  })

  it('issues the selected official PDF and refreshes the register', async () => {
    await settle()
    const button = [...host.querySelectorAll('button')].find((item) => item.textContent === 'Émettre le PDF')
    await act(async () => {
      button?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
      await new Promise((resolve) => setTimeout(resolve, 10))
    })
    expect(mockIssue).toHaveBeenCalledWith('student-1', 'ENROLLMENT_CERTIFICATE')
    expect(host.textContent).toContain('Document émis')
    expect(mockList).toHaveBeenCalledTimes(2)
  })
})
