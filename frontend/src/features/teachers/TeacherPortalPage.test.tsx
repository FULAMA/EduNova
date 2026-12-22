// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, expect, it, vi } from 'vitest'

import TeacherPortalPage from './TeacherPortalPage'
import {
  getMyAssignedClassStudents,
  getMyTeacherAssignments,
} from './teacher-portal.service'

vi.mock('./teacher-portal.service', () => ({
  getMyTeacherAssignments: vi.fn(),
  getMyAssignedClassStudents: vi.fn(),
}))

vi.mock('./TeacherAttendancePanel', () => ({ default: () => null }))
vi.mock('./TeacherAssessmentPanel', () => ({ default: () => null }))
vi.mock('../communications/PublishedAnnouncements', () => ({ default: () => null }))

const mockAssignments = vi.mocked(getMyTeacherAssignments)
const mockRoster = vi.mocked(getMyAssignedClassStudents)
let root: Root | undefined
let host: HTMLDivElement

afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  vi.clearAllMocks()
})

it('shows the teacher assignment summary without exposing raw identifiers', async () => {
  mockAssignments.mockResolvedValue([{
    tenant_id: 'tenant-id', teacher_user_id: 'teacher-id',
    academic_class_id: 'class-id', academic_class_label: '6e Math-Physique',
    subject_id: 'subject-id', subject_label: 'Physique',
    academic_year_id: 'year-id', academic_year_label: '2026-2027', assigned_by: 'admin-id',
    assigned_at: '2026-06-20T12:00:00Z',
  }])
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)

  await act(async () => root?.render(createElement(TeacherPortalPage)))

  expect(host.textContent).toContain('1 affectation enregistrée')
  expect(host.textContent).toContain('Physique')
  expect(host.textContent).toContain('6e Math-Physique')
  expect(host.textContent).toContain('2026-2027')
  expect(host.textContent).not.toContain('class-id')
  expect(host.textContent).not.toContain('subject-id')
})


it('loads only the roster of the selected teacher assignment', async () => {
  mockAssignments.mockResolvedValue([{
    tenant_id: 'tenant-id', teacher_user_id: 'teacher-id',
    academic_class_id: 'class-id', academic_class_label: '6e Math-Physique',
    subject_id: 'subject-id', subject_label: 'Physique',
    academic_year_id: 'year-id', academic_year_label: '2026-2027', assigned_by: 'admin-id',
    assigned_at: '2026-06-20T12:00:00Z',
  }])
  mockRoster.mockResolvedValue([{
    id: 'student-id', first_name: 'Amina', last_name: 'Kabila', registration_number: 'EDU-001',
  }])
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)

  await act(async () => root?.render(createElement(TeacherPortalPage)))
  const button = Array.from(host.querySelectorAll('button')).find((item) => item.textContent === 'Consulter les élèves')
  expect(button).toBeTruthy()
  await act(async () => button?.click())

  expect(mockRoster).toHaveBeenCalledWith('class-id', 'year-id')
  expect(host.textContent).toContain('Kabila Amina')
  expect(host.textContent).toContain('EDU-001')
})


it('exposes individual assessments and no longer exposes the manual gradebook to teachers', async () => {
  mockAssignments.mockResolvedValue([{
    tenant_id: 'tenant-id', teacher_user_id: 'teacher-id',
    academic_class_id: 'class-id', academic_class_label: '6e Math-Physique',
    subject_id: 'subject-id', subject_label: 'Physique',
    academic_year_id: 'year-id', academic_year_label: '2026-2027', assigned_by: 'admin-id',
    assigned_at: '2026-06-20T12:00:00Z',
  }])
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)

  await act(async () => root?.render(createElement(TeacherPortalPage)))
  expect(host.textContent).toContain('Évaluations individuelles')
  expect(host.textContent).not.toContain('Cahier manuel exceptionnel')
  expect(host.textContent).not.toContain('Enregistrer toutes les notes saisies')
})
