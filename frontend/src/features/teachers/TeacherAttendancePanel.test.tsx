// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, expect, it, vi } from 'vitest'

import { getAttendanceRoster, recordClassAttendance } from '../attendance/attendance.service'
import { getMyGradeEntryPeriods, type TeacherAssignment } from './teacher-portal.service'
import TeacherAttendancePanel from './TeacherAttendancePanel'

vi.mock('../attendance/attendance.service', () => ({
  getAttendanceRoster: vi.fn(),
  recordClassAttendance: vi.fn(),
}))

vi.mock('./teacher-portal.service', () => ({ getMyGradeEntryPeriods: vi.fn() }))

const mockRoster = vi.mocked(getAttendanceRoster)
const mockRecord = vi.mocked(recordClassAttendance)
const mockPeriods = vi.mocked(getMyGradeEntryPeriods)

let root: Root | undefined
let host: HTMLDivElement

afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  vi.clearAllMocks()
})

it('lets an assigned teacher review and record an attendance call', async () => {
  mockPeriods.mockResolvedValue([{
    id: 'period-1', name: 'Trimestre 1', start_date: '2026-09-01', end_date: '2026-12-20',
  }])
  mockRoster.mockResolvedValue([{
    student_id: 'student-1', first_name: 'Amina', last_name: 'Kabila',
    status: null, justified: false,
  }])
  mockRecord.mockResolvedValue([])
  const assignment: TeacherAssignment = {
    tenant_id: 'tenant-1', teacher_user_id: 'teacher-1',
    academic_class_id: 'class-1', academic_class_label: '6e A',
    subject_id: 'subject-1', subject_label: 'Mathématiques',
    academic_year_id: 'year-1', academic_year_label: '2026-2027',
    assigned_by: 'admin-1', assigned_at: '2026-09-01T00:00:00Z',
  }
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)

  await act(async () => {
    root?.render(createElement(TeacherAttendancePanel, { assignments: [assignment] }))
    await new Promise((resolve) => setTimeout(resolve, 0))
  })

  expect(host.textContent).toContain('Faire l’appel')
  expect(host.textContent).toContain('Kabila Amina')
  const review = Array.from(host.querySelectorAll('button')).find((button) => button.textContent === 'Vérifier et enregistrer l’appel')
  await act(async () => review?.click())
  const confirm = Array.from(host.querySelectorAll('button')).find((button) => button.textContent === 'Confirmer l’appel')
  await act(async () => confirm?.click())

  expect(mockRecord).toHaveBeenCalledWith(expect.objectContaining({
    academic_class_id: 'class-1',
    academic_year_id: 'year-1',
    academic_period_id: 'period-1',
    entries: [{ student_id: 'student-1', status: 'PRESENT', justified: false }],
  }))
  expect(host.textContent).toContain('Appel enregistré pour 1 élève.')
})
