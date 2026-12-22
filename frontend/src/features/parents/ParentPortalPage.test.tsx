// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import ParentPortalPage from './ParentPortalPage'
import {
  getChildAcademicPeriods,
  getChildAttendance,
  getChildBillingSummary,
  getChildReportCards,
  getParentChildren,
} from './parent-portal.service'

vi.mock('./parent-portal.service', () => ({
  getChildReportCards: vi.fn(),
  getChildAcademicPeriods: vi.fn(),
  getChildAttendance: vi.fn(),
  getChildBillingSummary: vi.fn(),
  getParentChildren: vi.fn(),
  downloadChildReportCardPdf: vi.fn(),
}))

vi.mock('../communications/PublishedAnnouncements', () => ({ default: () => null }))

const mockChildren = vi.mocked(getParentChildren)
const mockCards = vi.mocked(getChildReportCards)
const mockBilling = vi.mocked(getChildBillingSummary)
let root: Root | undefined
let host: HTMLDivElement

afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  vi.clearAllMocks()
})

beforeEach(() => {
  mockBilling.mockResolvedValue({ balances: [], items: [] })
  vi.mocked(getChildAcademicPeriods).mockResolvedValue([])
  vi.mocked(getChildAttendance).mockResolvedValue([])
})

it('shows only official bulletins for linked children', async () => {
  mockChildren.mockResolvedValue([{
    student: {
      id: 'student-1', first_name: 'Amina', last_name: 'Kabila',
      email: null, registration_number: null, active: true,
    },
    relationship_type: 'LEGAL_GUARDIAN',
  }])
  mockCards.mockResolvedValue([{
    id: 'report-1', academic_period_id: 'period-1', report_version: 2,
    status: 'ISSUED', issued_at: '2026-06-20T12:00:00Z',
  }])
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)

  await act(async () => root?.render(createElement(ParentPortalPage)))

  expect(host.textContent).toContain('Amina Kabila')
  expect(host.textContent).toContain('Responsable légal')
  expect(host.textContent).toContain('Bulletin officiel · version 2')
  expect(host.textContent).toContain('Présences et absences')
  expect(host.textContent).toContain('Frais scolaires')
  expect(host.querySelector('a[href="#parent-report-cards"]')).not.toBeNull()
  expect(host.textContent).not.toContain('Factures')
  expect(mockCards).toHaveBeenCalledWith('student-1')
})

it('explains when no student is officially associated with the parent account', async () => {
  mockChildren.mockResolvedValue([])
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)

  await act(async () => root?.render(createElement(ParentPortalPage)))

  expect(host.textContent).toContain('Aucun élève n’est associé')
  expect(mockCards).not.toHaveBeenCalled()
})
