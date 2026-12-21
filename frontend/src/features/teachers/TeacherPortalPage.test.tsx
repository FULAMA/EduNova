// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, expect, it, vi } from 'vitest'

import TeacherPortalPage from './TeacherPortalPage'
import {
  getMyAssignedClassStudents,
  getMyTeacherAssignments,
  getMyGradeEntryPeriods,
  getMyGradebook,
  saveTeacherSubjectAverage,
} from './teacher-portal.service'

vi.mock('./teacher-portal.service', () => ({
  getMyTeacherAssignments: vi.fn(),
  getMyAssignedClassStudents: vi.fn(),
  getMyGradeEntryPeriods: vi.fn(),
  getMyGradebook: vi.fn(),
  saveTeacherSubjectAverage: vi.fn(),
}))

vi.mock('./TeacherAttendancePanel', () => ({ default: () => null }))
vi.mock('../communications/PublishedAnnouncements', () => ({ default: () => null }))

const mockAssignments = vi.mocked(getMyTeacherAssignments)
const mockRoster = vi.mocked(getMyAssignedClassStudents)
const mockPeriods = vi.mocked(getMyGradeEntryPeriods)
const mockGradebook = vi.mocked(getMyGradebook)
const mockSaveAverage = vi.mocked(saveTeacherSubjectAverage)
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


it('opens an assigned gradebook and records a subject average for an eligible student', async () => {
  mockAssignments.mockResolvedValue([{
    tenant_id: 'tenant-id', teacher_user_id: 'teacher-id',
    academic_class_id: 'class-id', academic_class_label: '6e Math-Physique',
    subject_id: 'subject-id', subject_label: 'Physique',
    academic_year_id: 'year-id', academic_year_label: '2026-2027', assigned_by: 'admin-id',
    assigned_at: '2026-06-20T12:00:00Z',
  }])
  mockPeriods.mockResolvedValue([{
    id: 'period-id', name: 'Trimestre 1',
    start_date: '2026-09-01', end_date: '2026-12-20',
  }])
  mockGradebook.mockResolvedValue({
    academic_class_id: 'class-id',
    academic_year_id: 'year-id',
    subject_id: 'subject-id',
    academic_period_id: 'period-id',
    period_name: 'Trimestre 1',
    students: [{
      student_id: 'student-id',
      first_name: 'Amina',
      last_name: 'Kabila',
      registration_number: 'EDU-001',
      record_status: 'DRAFT',
      record_version: 1,
      grading_scale: 20,
      average: null,
      entry_status: 'READY',
      can_enter: true,
    }],
  })
  mockSaveAverage.mockResolvedValue({
    subject_id: 'subject-id', average: 15.5, coefficient: 2,
  })
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)

  await act(async () => root?.render(createElement(TeacherPortalPage)))
  const button = Array.from(host.querySelectorAll('button')).find((item) => item.textContent === 'Carnet de notes')
  await act(async () => button?.click())

  expect(mockPeriods).toHaveBeenCalledOnce()
  expect(mockGradebook).toHaveBeenCalledWith(expect.objectContaining({
    academic_class_id: 'class-id',
    subject_id: 'subject-id',
  }), 'period-id')
  expect(host.textContent).toContain('Amina')
  expect(host.textContent).toContain('Moyenne / 20')

  const input = host.querySelector('input[type="number"]') as HTMLInputElement
  await act(async () => {
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set
    setter?.call(input, '15.5')
    input.dispatchEvent(new Event('input', { bubbles: true }))
    input.dispatchEvent(new Event('change', { bubbles: true }))
  })
  const saveButton = Array.from(host.querySelectorAll('button')).find((item) => item.textContent === 'Enregistrer')
  await act(async () => saveButton?.click())

  expect(mockSaveAverage).toHaveBeenCalledWith('student-id', 'period-id', 'subject-id', 15.5)
  expect(host.textContent).toContain('Moyenne enregistrée')
})

it('saves all valid teacher grade entries sequentially and refreshes the gradebook', async () => {
  mockAssignments.mockResolvedValue([{
    tenant_id: 'tenant-id', teacher_user_id: 'teacher-id',
    academic_class_id: 'class-id', academic_class_label: '6e Math-Physique',
    subject_id: 'subject-id', subject_label: 'Physique',
    academic_year_id: 'year-id', academic_year_label: '2026-2027', assigned_by: 'admin-id',
    assigned_at: '2026-06-20T12:00:00Z',
  }])
  mockPeriods.mockResolvedValue([{
    id: 'period-id', name: 'Trimestre 1',
    start_date: '2026-09-01', end_date: '2026-12-20',
  }])
  const initialRows = [
    { student_id: 'student-1', first_name: 'Amina', last_name: 'Kabila', registration_number: 'EDU-001', record_status: 'DRAFT' as const, record_version: 1, grading_scale: 20, average: null, entry_status: 'READY' as const, can_enter: true },
    { student_id: 'student-2', first_name: 'Jean', last_name: 'Mwamba', registration_number: 'EDU-002', record_status: 'DRAFT' as const, record_version: 1, grading_scale: 20, average: null, entry_status: 'READY' as const, can_enter: true },
  ]
  mockGradebook
    .mockResolvedValueOnce({
      academic_class_id: 'class-id', academic_year_id: 'year-id',
      subject_id: 'subject-id', academic_period_id: 'period-id',
      period_name: 'Trimestre 1', students: initialRows,
    })
    .mockResolvedValueOnce({
      academic_class_id: 'class-id', academic_year_id: 'year-id',
      subject_id: 'subject-id', academic_period_id: 'period-id',
      period_name: 'Trimestre 1',
      students: initialRows.map((student, index) => ({
        ...student,
        average: index === 0 ? 14 : 16,
        entry_status: 'RECORDED' as const,
        can_enter: false,
      })),
    })
  mockSaveAverage.mockResolvedValue({ subject_id: 'subject-id', average: 14, coefficient: 1 })
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)

  await act(async () => root?.render(createElement(TeacherPortalPage)))
  const openButton = Array.from(host.querySelectorAll('button')).find((item) => item.textContent === 'Carnet de notes')
  await act(async () => openButton?.click())

  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set
  const inputs = Array.from(host.querySelectorAll('input[type="number"]')) as HTMLInputElement[]
  await act(async () => {
    setter?.call(inputs[0], '14')
    inputs[0].dispatchEvent(new Event('input', { bubbles: true }))
    inputs[0].dispatchEvent(new Event('change', { bubbles: true }))
    setter?.call(inputs[1], '16')
    inputs[1].dispatchEvent(new Event('input', { bubbles: true }))
    inputs[1].dispatchEvent(new Event('change', { bubbles: true }))
  })

  const bulkButton = Array.from(host.querySelectorAll('button')).find((item) => item.textContent === 'Enregistrer toutes les notes saisies')
  expect(bulkButton).toBeTruthy()
  await act(async () => bulkButton?.click())

  expect(mockSaveAverage).toHaveBeenNthCalledWith(1, 'student-1', 'period-id', 'subject-id', 14)
  expect(mockSaveAverage).toHaveBeenNthCalledWith(2, 'student-2', 'period-id', 'subject-id', 16)
  expect(mockGradebook).toHaveBeenCalledTimes(2)
  expect(host.textContent).toContain('2 note(s) enregistrée(s)')
})
