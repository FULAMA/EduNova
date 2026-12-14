// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, expect, it, vi } from 'vitest'

import TimetablePage from './TimetablePage'
import { useCurrentUser } from '../auth/components/useCurrentUser'
import { listAcademicClasses } from '../classes/classes.service'
import { listAcademicYears } from '../enrollments/enrollment.service'
import { getMyTeacherAssignments } from '../teachers/teacher-portal.service'
import {
  listMyTimetableSessions,
  listTeacherAssignmentsByClass,
  listTimetableClassOptions,
  listTimetableSessions,
} from './timetable.service'

vi.mock('../auth/components/useCurrentUser', () => ({ useCurrentUser: vi.fn() }))
vi.mock('../classes/classes.service', () => ({ listAcademicClasses: vi.fn() }))
vi.mock('../enrollments/enrollment.service', () => ({ listAcademicYears: vi.fn() }))
vi.mock('../teachers/teacher-portal.service', () => ({ getMyTeacherAssignments: vi.fn() }))
vi.mock('./timetable.service', () => ({
  createTimetableSession: vi.fn(),
  listMyTimetableSessions: vi.fn(),
  listTeacherAssignmentsByClass: vi.fn(),
  listTimetableClassOptions: vi.fn(),
  listTimetableSessions: vi.fn(),
  publishTimetableSession: vi.fn(),
}))

const mockUser = vi.mocked(useCurrentUser)
const mockClasses = vi.mocked(listAcademicClasses)
const mockYears = vi.mocked(listAcademicYears)
const mockTeacherAssignments = vi.mocked(getMyTeacherAssignments)
const mockMySessions = vi.mocked(listMyTimetableSessions)
const mockClassAssignments = vi.mocked(listTeacherAssignmentsByClass)
const mockClassOptions = vi.mocked(listTimetableClassOptions)
const mockSessions = vi.mocked(listTimetableSessions)

let root: Root | undefined
let host: HTMLDivElement

afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  vi.clearAllMocks()
})

function mount() {
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
}

it('loads the management planning form and its academic references', async () => {
  mockUser.mockReturnValue({ role: 'ADMIN' } as never)
  mockSessions.mockResolvedValue({ items: [], total: 0 })
  mockClasses.mockResolvedValue([{ id: 'class-1', name: '6e Math-Physique' }] as never)
  mockYears.mockResolvedValue([{ id: 'year-1', label: '2026-2027', status: 'ACTIVE' }] as never)
  mockClassOptions.mockResolvedValue([{ id: 'option-1', name: 'Option Scientifique' }])
  mockClassAssignments.mockResolvedValue([{
    tenant_id: 'tenant-1', teacher_user_id: 'teacher-1', academic_class_id: 'class-1',
    academic_class_label: '6e Math-Physique', subject_id: 'subject-1',
    subject_label: 'Mathématiques', academic_year_id: 'year-1',
    academic_year_label: '2026-2027', assigned_by: 'admin-1', assigned_at: '2026-01-01T00:00:00Z',
  }])

  mount()
  await act(async () => {
    root?.render(createElement(TimetablePage))
    await Promise.resolve()
    await Promise.resolve()
    await Promise.resolve()
    await Promise.resolve()
  })

  expect(host.textContent).toContain('Emploi du temps')
  expect(host.textContent).toContain('Planifier une séance')
  expect(host.textContent).toContain('6e Math-Physique')
  expect(host.textContent).toContain('Mathématiques')
  expect(host.textContent).toContain('2026-2027')
})

it('shows only the authenticated teacher schedule with resolved labels', async () => {
  mockUser.mockReturnValue({ role: 'PROF' } as never)
  mockMySessions.mockResolvedValue({
    total: 1,
    items: [{
      id: 'session-1', tenant_id: 'tenant-1', academic_class_id: 'class-1', academic_option_id: null,
      subject_id: 'subject-1', teacher_user_id: 'teacher-1', academic_year_id: 'year-1',
      session_date: '2027-01-12', starts_at: '08:00:00', ends_at: '09:00:00',
      room: 'Salle 4', status: 'PUBLISHED', created_by: 'admin-1',
      created_at: '2027-01-01T00:00:00Z', updated_at: '2027-01-01T00:00:00Z', version: 2,
    }],
  })
  mockTeacherAssignments.mockResolvedValue([{
    tenant_id: 'tenant-1', teacher_user_id: 'teacher-1', academic_class_id: 'class-1',
    academic_class_label: '6e Math-Physique', subject_id: 'subject-1',
    subject_label: 'Mathématiques', academic_year_id: 'year-1',
    academic_year_label: '2026-2027', assigned_by: 'admin-1', assigned_at: '2026-01-01T00:00:00Z',
  }])

  mount()
  await act(async () => {
    root?.render(createElement(TimetablePage))
    await Promise.resolve()
    await Promise.resolve()
    await Promise.resolve()
  })

  expect(host.textContent).toContain('Mon planning')
  expect(host.textContent).toContain('6e Math-Physique')
  expect(host.textContent).toContain('Mathématiques')
  expect(host.textContent).toContain('Salle 4')
  expect(host.textContent).not.toContain('Planifier une séance')
  expect(mockClassAssignments).not.toHaveBeenCalled()
})
