// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import {
  archiveStudentDocument, listStudentDossierTimeline, listStudentDocuments,
} from '../services/student-documents.service'
import { StudentDocumentsPanel } from './StudentDocumentsPanel'

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true
vi.mock('../services/student-documents.service', () => ({
  archiveStudentDocument: vi.fn(), documentTypeLabels: { BIRTH_CERTIFICATE: 'Acte de naissance' },
  downloadStudentDocument: vi.fn(), listStudentDossierTimeline: vi.fn(),
  listStudentDocuments: vi.fn(), uploadStudentDocument: vi.fn(),
}))

const mockList = vi.mocked(listStudentDocuments)
const mockTimeline = vi.mocked(listStudentDossierTimeline)
const mockArchive = vi.mocked(archiveStudentDocument)
let root: Root
let host: HTMLDivElement

const documentItem = {
  id: 'doc-1', student_id: 'student-1', document_type: 'BIRTH_CERTIFICATE',
  title: 'Acte de naissance', filename: 'acte.pdf', mime_type: 'application/pdf',
  file_size: 1024, sha256: 'a'.repeat(64), issued_on: null, expires_on: null,
  description: null, status: 'ACTIVE' as const, uploaded_at: '2026-12-15T10:00:00Z',
  archived_at: null,
}

async function settle() {
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 10)) })
}

describe('StudentDocumentsPanel', () => {
  beforeEach(async () => {
    mockList.mockResolvedValue([documentItem])
    mockTimeline.mockResolvedValue([{
      id: 'event-1', category: 'DOCUMENT', action: 'UPLOADED', actor_id: 'user-12345678',
      actor_role: 'ADMIN', details: '{}', occurred_at: '2026-12-15T10:00:00Z',
    }])
    mockArchive.mockResolvedValue()
    host = document.createElement('div')
    document.body.append(host)
    root = createRoot(host)
    await act(async () => {
      root.render(createElement(StudentDocumentsPanel, { studentId: 'student-1' }))
      await new Promise((resolve) => setTimeout(resolve, 10))
    })
  })

  afterEach(() => {
    act(() => root?.unmount())
    host?.remove()
    vi.resetAllMocks()
  })

  it('lists administrative documents and their audit timeline', async () => {
    await settle()
    expect(host.textContent).toContain('Acte de naissance')
    expect(host.textContent).toContain('acte.pdf')
    expect(host.textContent).toContain('Chronologie du dossier')
    expect(mockList).toHaveBeenCalledWith('student-1')
    expect(mockTimeline).toHaveBeenCalledWith('student-1')
  })

  it('archives a document without removing it from the dossier history', async () => {
    await settle()
    const archiveButton = [...host.querySelectorAll('button')].find((button) => button.textContent === 'Archiver')
    expect(archiveButton).toBeDefined()
    await act(async () => {
      archiveButton?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
      await new Promise((resolve) => setTimeout(resolve, 10))
    })
    expect(mockArchive).toHaveBeenCalledWith('student-1', 'doc-1')
  })
})
