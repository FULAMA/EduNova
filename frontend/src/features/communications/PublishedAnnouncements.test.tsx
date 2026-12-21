// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, expect, it, vi } from 'vitest'

import { listPublishedAnnouncements, type Announcement } from './announcements.service'
import PublishedAnnouncements from './PublishedAnnouncements'

vi.mock('./announcements.service', () => ({ listPublishedAnnouncements: vi.fn() }))

const mockList = vi.mocked(listPublishedAnnouncements)
let root: Root | undefined
let host: HTMLDivElement

afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  vi.clearAllMocks()
})

it('shows only announcements returned for the active portal role', async () => {
  const item: Announcement = {
    id: 'notice-1', tenant_id: 'school-1', title: 'Réunion des parents',
    body: 'Samedi à 9 h.', audience: 'PARENTS', status: 'PUBLISHED',
    created_at: '2026-12-20T08:00:00Z', published_at: '2026-12-20T09:00:00Z', archived_at: null,
  }
  mockList.mockResolvedValue([item])
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)

  await act(async () => {
    root?.render(createElement(PublishedAnnouncements))
    await new Promise((resolve) => setTimeout(resolve, 0))
  })

  expect(host.textContent).toContain('Informations de l’établissement')
  expect(host.textContent).toContain('Réunion des parents')
  expect(host.textContent).toContain('Samedi à 9 h.')
})
