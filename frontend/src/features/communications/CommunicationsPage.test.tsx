// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, expect, it, vi } from 'vitest'

import CommunicationsPage from './CommunicationsPage'
import {
  createAnnouncement,
  listAnnouncements,
  type Announcement,
} from './announcements.service'

vi.mock('./announcements.service', () => ({
  createAnnouncement: vi.fn(),
  listAnnouncements: vi.fn(),
  publishAnnouncement: vi.fn(),
  archiveAnnouncement: vi.fn(),
}))

const mockCreate = vi.mocked(createAnnouncement)
const mockList = vi.mocked(listAnnouncements)
let root: Root | undefined
let host: HTMLDivElement

afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  vi.clearAllMocks()
})

it('creates a draft with a clear audience and shows it in the announcement list', async () => {
  const draft: Announcement = {
    id: 'notice-1', tenant_id: 'school-1', title: 'Réunion des parents',
    body: 'Samedi à 9 h.', audience: 'PARENTS', status: 'DRAFT',
    created_at: '2026-12-20T08:00:00Z', published_at: null, archived_at: null,
  }
  mockList.mockResolvedValueOnce([]).mockResolvedValueOnce([draft])
  mockCreate.mockResolvedValue(draft)
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)

  await act(async () => {
    root?.render(createElement(CommunicationsPage))
    await new Promise((resolve) => setTimeout(resolve, 0))
  })
  const fields = host.querySelectorAll('input, textarea, select')
  const setValue = (element: HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement, value: string) => {
    const prototype = element instanceof HTMLTextAreaElement
      ? HTMLTextAreaElement.prototype
      : element instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype
    Object.getOwnPropertyDescriptor(prototype, 'value')?.set?.call(element, value)
    element.dispatchEvent(new Event('input', { bubbles: true }))
    element.dispatchEvent(new Event('change', { bubbles: true }))
  }

  await act(async () => {
    setValue(fields[0] as HTMLInputElement, draft.title)
    setValue(fields[1] as HTMLTextAreaElement, draft.body)
    setValue(fields[2] as HTMLSelectElement, draft.audience)
  })
  const form = host.querySelector('form')
  await act(async () => form?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })))

  expect(mockCreate).toHaveBeenCalledWith({ title: draft.title, body: draft.body, audience: 'PARENTS' })
  expect(host.textContent).toContain('Brouillon enregistré')
  expect(host.textContent).toContain('Réunion des parents')
  expect(host.textContent).toContain('Parents · Brouillon')
})
