// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '../../shared/api/client'
import { listAcademicClasses, listAcademicOptions, listClassOptions } from '../classes/classes.service'
import { listStudents } from '../students/services/student.service'
import { getAnnualReview, type AnnualReviewOptions } from './annualReview.service'
import {
  activateAcademicYear,
  changeStudentAssignmentStatus,
  createEnrollment,
  listAcademicYears,
  listStudentAssignments,
  listStudentEnrollments,
  transferEnrollment,
  promoteStudent,
  type AcademicYear,
  type StudentAssignment,
} from './enrollment.service'
import type { Student } from '../students/types/student.types'
import EnrollmentsPage from './EnrollmentsPage'

vi.mock('../classes/classes.service', () => ({
  listAcademicClasses: vi.fn(),
  listAcademicOptions: vi.fn(),
  listClassOptions: vi.fn(),
}))

vi.mock('../students/services/student.service', () => ({

  listStudents: vi.fn(),
}))

vi.mock('./annualReview.service', () => ({
  getAnnualReview: vi.fn(),
  prepareAnnualReview: vi.fn(),
  validateAnnualReview: vi.fn(),
}))

vi.mock('./enrollment.service', () => ({
  activateAcademicYear: vi.fn(),
  changeStudentAssignmentStatus: vi.fn(),
  createAcademicYear: vi.fn(),
  createEnrollment: vi.fn(),
  createStudentAssignment: vi.fn(),
  listAcademicYears: vi.fn(),
  listStudentAssignments: vi.fn(),
  listStudentEnrollments: vi.fn(),
  transferEnrollment: vi.fn(),
  promoteStudent: vi.fn(),
}))

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const mockListClasses = vi.mocked(listAcademicClasses)
const mockListOptions = vi.mocked(listAcademicOptions)
const mockListClassOptions = vi.mocked(listClassOptions)
const mockListStudents = vi.mocked(listStudents)
const mockGetAnnualReview = vi.mocked(getAnnualReview)
const mockListYears = vi.mocked(listAcademicYears)
const mockListAssignments = vi.mocked(listStudentAssignments)
const mockListEnrollments = vi.mocked(listStudentEnrollments)
const mockTransferEnrollment = vi.mocked(transferEnrollment)
const mockChangeStatus = vi.mocked(changeStudentAssignmentStatus)
const mockActivateYear = vi.mocked(activateAcademicYear)
const mockCreateEnrollment = vi.mocked(createEnrollment)
const mockPromoteStudent = vi.mocked(promoteStudent)

let root: Root
let host: HTMLDivElement

async function settle() {
  await act(async () => {
    await Promise.resolve()
    await Promise.resolve()
    await Promise.resolve()
  })
}

const defaultYears: AcademicYear[] = [
  { id: 'y1', label: '2026-2027', start_date: '2026-09-01', end_date: '2027-07-31', status: 'ACTIVE' },
]

const defaultStudents: Student[] = [
  { id: 's1', firstName: 'Marie', lastName: 'Curie', status: 'active' },
]

const defaultClasses = [
  { id: 'c1', name: 'Terminale S', active: true },
]

describe('EnrollmentsPage', () => {
  beforeEach(() => {
    mockListYears.mockResolvedValue(defaultYears)
    mockListStudents.mockResolvedValue(defaultStudents)
    mockGetAnnualReview.mockResolvedValue({ year_closed: false, calendars: [], review: null })
    mockListClasses.mockResolvedValue(defaultClasses)
    mockListOptions.mockResolvedValue([])
    mockListClassOptions.mockResolvedValue([])
    mockListAssignments.mockResolvedValue([])
    mockListEnrollments.mockResolvedValue([])
    mockCreateEnrollment.mockResolvedValue({ id: 'e-new', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', enrollment_date: '2026-09-01', end_date: null, status: 'ACTIVE', previous_establishment: null, previous_class: null, transfer_reason: null })
    mockTransferEnrollment.mockResolvedValue({ id: 'e2', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', enrollment_date: '2026-09-01', end_date: null, status: 'ACTIVE', previous_establishment: null, previous_class: null, transfer_reason: null })

    host = document.createElement('div')
    document.body.append(host)
    root = createRoot(host)
  })

  afterEach(() => {
    act(() => root.unmount())
    host.remove()
    vi.resetAllMocks()
  })


  it('ignores annual review responses for the previously selected student', async () => {
    mockListYears.mockResolvedValue([
      { id: 'y0', label: '2025-2026', start_date: '2025-09-01', end_date: '2026-07-31', status: 'CLOSED' },
      ...defaultYears,
    ])
    mockListStudents.mockResolvedValue([...defaultStudents, { id: 's2', firstName: 'Ada', lastName: 'Diallo', status: 'active' }])
    mockListAssignments.mockImplementation(async (id) => [{
      id: 'a-' + id, student_id: id, academic_year_id: 'y0', academic_class_id: 'c1',
      academic_option_id: null, status: 'ACTIVE',
    }])
    let finishFirst!: (options: AnnualReviewOptions) => void
    mockGetAnnualReview.mockImplementation((id) => id === 's1'
      ? new Promise((resolve) => { finishFirst = resolve })
      : Promise.resolve({ year_closed: true, calendars: [{ id: 'cal-s2', name: 'Calendrier S2' }], review: null }))
    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()
    const student = host.querySelector('section[aria-labelledby="admission-title"] select') as HTMLSelectElement
    await act(async () => {
      student.value = 's2'
      student.dispatchEvent(new Event('change', { bubbles: true }))
    })
    await settle()
    await act(async () => {
      finishFirst({ year_closed: true, calendars: [{ id: 'cal-s1', name: 'Calendrier S1' }], review: null })
    })
    await settle()
    const annualForm = host.querySelector('section[aria-labelledby="promotion-title"] form') as HTMLFormElement
    expect(annualForm.querySelector('select')?.value).toBe('cal-s2')
    expect(annualForm.textContent).toContain('Calendrier S2')
    expect(annualForm.textContent).not.toContain('Calendrier S1')
  })

  it('shows contextual empty states after successful empty year and assignment responses', async () => {
    mockListYears.mockResolvedValue([])
    mockListAssignments.mockResolvedValue([])

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()

    expect(host.querySelector('main.enrollments-page')).not.toBeNull()
    expect(host.querySelectorAll('.enrollments-page__section')).toHaveLength(4)
    expect(host.querySelectorAll('.enrollments-page__form')).toHaveLength(3)
    expect(host.textContent).toContain('Aucune année scolaire n’est configurée.')
    expect(host.textContent).toContain('Aucune affectation n’est enregistrée pour cet élève.')
    expect(host.querySelector('[role="alert"]')).toBeNull()
  })

  it('submits an atomic admission with the selected academic year and class', async () => {
    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()

    const section = host.querySelector('section[aria-labelledby="admission-title"]')!
    const form = section.querySelector('form')!
    await act(async () => {
      form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
      await Promise.resolve()
      await Promise.resolve()
    })

    expect(mockCreateEnrollment).toHaveBeenCalledWith(expect.objectContaining({
      student_id: 's1',
      academic_year_id: 'y1',
      academic_class_id: 'c1',
    }))
    expect(host.textContent).toContain('Admission enregistrée.')
  })

  it('submits an internal transfer and refreshes enrollment history and assignments', async () => {
    mockListClasses.mockResolvedValue([
      { id: 'c1', name: 'Terminale S', active: true },
      { id: 'c2', name: 'Terminale Math-Physique', active: true },
    ])
    mockListEnrollments.mockResolvedValue([{
      id: 'e1', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1',
      enrollment_date: '2026-09-01', end_date: null, status: 'ACTIVE',
      previous_establishment: null, previous_class: null, transfer_reason: null,
    }])

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()

    const section = host.querySelector('section[aria-labelledby="enrollment-history-title"]')!
    const target = section.querySelectorAll('select')[1] as HTMLSelectElement
    await act(async () => {
      const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value')?.set
      setter?.call(target, 'c2')
      target.dispatchEvent(new Event('change', { bubbles: true }))
    })
    const form = section.querySelector('form')!
    await act(async () => {
      form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
      await Promise.resolve()
      await Promise.resolve()
    })

    expect(mockTransferEnrollment).toHaveBeenCalledWith('e1', expect.objectContaining({
      new_class_id: 'c2',
    }))
    expect(host.textContent).toContain('Transfert interne enregistré.')
  })

  it('submits an external transfer with destination provenance', async () => {
    mockListEnrollments.mockResolvedValue([{
      id: 'e1', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1',
      enrollment_date: '2026-09-01', end_date: null, status: 'ACTIVE',
      previous_establishment: null, previous_class: null, transfer_reason: null,
    }])

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()

    const section = host.querySelector('section[aria-labelledby="enrollment-history-title"]')!
    const selects = section.querySelectorAll('select')
    await act(async () => {
      const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value')?.set
      setter?.call(selects[0], 'external')
      selects[0].dispatchEvent(new Event('change', { bubbles: true }))
    })
    const destination = section.querySelector('input[maxlength="200"]') as HTMLInputElement
    await act(async () => {
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set
      setter?.call(destination, 'Lycée Technique de Kinshasa')
      destination.dispatchEvent(new Event('input', { bubbles: true }))
    })
    const form = section.querySelector('form')!
    await act(async () => {
      form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
      await Promise.resolve()
      await Promise.resolve()
    })

    expect(mockTransferEnrollment).toHaveBeenCalledWith('e1', expect.objectContaining({
      external_destination: 'Lycée Technique de Kinshasa',
    }))
    expect(host.textContent).toContain('Sortie vers un autre établissement enregistrée.')
  })

  it('shows a loading status before showing an empty assignment result', async () => {
    let resolveAssignments!: (assignments: StudentAssignment[]) => void
    mockListAssignments.mockReturnValue(new Promise((resolve) => {
      resolveAssignments = resolve
    }))

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()

    expect(host.textContent).toContain('Chargement des affectations de cet élève…')
    expect(host.textContent).not.toContain('Aucune affectation n’est enregistrée pour cet élève.')

    await act(async () => {
      resolveAssignments([])
      await Promise.resolve()
    })

    expect(host.textContent).toContain('Aucune affectation n’est enregistrée pour cet élève.')
  })

  it('hides the previous student assignments as soon as the selection changes', async () => {
    const previous: StudentAssignment = { id: 'old-a', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', academic_option_id: null, status: 'DRAFT' }
    const current: StudentAssignment = { ...previous, id: 'new-a', student_id: 's2', status: 'ACTIVE' }
    let resolveCurrent!: (rows: StudentAssignment[]) => void
    mockListStudents.mockResolvedValue([
      ...defaultStudents,
      { id: 's2', firstName: 'Ada', lastName: 'Lovelace', status: 'active' },
    ])
    mockListAssignments.mockResolvedValueOnce([previous]).mockReturnValueOnce(new Promise((resolve) => { resolveCurrent = resolve }))

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()
    expect(host.textContent).toContain('Affectation old-a: DRAFT')

    const studentSelect = host.querySelector('section[aria-labelledby="assignment-title"] select') as HTMLSelectElement
    await act(async () => {
      const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value')?.set
      setter?.call(studentSelect, 's2')
      studentSelect.dispatchEvent(new Event('change', { bubbles: true }))
    })
    expect(host.textContent).not.toContain('Affectation old-a: DRAFT')
    expect(host.textContent).toContain('Chargement des affectations de cet élève…')

    await act(async () => { resolveCurrent([current]); await Promise.resolve() })
    expect(host.textContent).toContain('Affectation new-a: ACTIVE')
  })

  it('offers a working retry after assignment loading fails for the newly selected student', async () => {
    const previous: StudentAssignment = { id: 'old-a', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', academic_option_id: null, status: 'DRAFT' }
    const current: StudentAssignment = { ...previous, id: 'new-a', student_id: 's2', status: 'ACTIVE' }
    mockListStudents.mockResolvedValue([
      ...defaultStudents,
      { id: 's2', firstName: 'Ada', lastName: 'Lovelace', status: 'active' },
    ])
    mockListAssignments.mockResolvedValueOnce([previous])
      .mockRejectedValueOnce(new ApiError(503, 'unavailable'))
      .mockResolvedValueOnce([current])

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()
    const studentSelect = host.querySelector('section[aria-labelledby="assignment-title"] select') as HTMLSelectElement
    await act(async () => {
      const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value')?.set
      setter?.call(studentSelect, 's2')
      studentSelect.dispatchEvent(new Event('change', { bubbles: true }))
    })
    await settle()

    const assignmentSection = host.querySelector('section[aria-labelledby="assignment-title"]')!
    expect(assignmentSection.querySelector('[role="alert"]')?.textContent).toContain('Les donnees d inscription ne peuvent pas etre chargees.')
    expect(assignmentSection.textContent).not.toContain('Affectation old-a: DRAFT')
    const retry = assignmentSection.querySelector('[role="alert"] button') as HTMLButtonElement
    await act(async () => { retry.click(); await Promise.resolve(); await Promise.resolve() })
    await settle()

    expect(mockListAssignments.mock.calls.map(([id]) => id)).toEqual(['s1', 's2', 's2'])
    expect(assignmentSection.textContent).toContain('Affectation new-a: ACTIVE')
    expect(assignmentSection.querySelector('[role="alert"]')).toBeNull()
  })

  it('ignores a late assignment response for the previously selected student', async () => {
    let resolveFirst!: (rows: StudentAssignment[]) => void
    let resolveSecond!: (rows: StudentAssignment[]) => void
    const first: StudentAssignment = { id: 'old-a', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', academic_option_id: null, status: 'DRAFT' }
    const second: StudentAssignment = { ...first, id: 'new-a', student_id: 's2', status: 'ACTIVE' }
    mockListStudents.mockResolvedValue([
      ...defaultStudents,
      { id: 's2', firstName: 'Ada', lastName: 'Lovelace', status: 'active' },
    ])
    mockListAssignments.mockImplementation((id) => id === 's1'
      ? new Promise((resolve) => { resolveFirst = resolve })
      : new Promise((resolve) => { resolveSecond = resolve }))

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()
    const studentSelect = host.querySelector('section[aria-labelledby="assignment-title"] select') as HTMLSelectElement
    await act(async () => {
      const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value')?.set
      setter?.call(studentSelect, 's2')
      studentSelect.dispatchEvent(new Event('change', { bubbles: true }))
    })
    await settle()

    await act(async () => { resolveSecond([second]); await Promise.resolve() })
    expect(host.textContent).toContain('Affectation new-a: ACTIVE')
    await act(async () => { resolveFirst([first]); await Promise.resolve() })
    expect(host.textContent).toContain('Affectation new-a: ACTIVE')
    expect(host.textContent).not.toContain('Affectation old-a: DRAFT')
  })

  it('explains when there are no available students or classes for an assignment', async () => {
    mockListStudents.mockResolvedValue([])
    mockListClasses.mockResolvedValue([])

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()

    expect(host.textContent).toContain('Aucun élève n’est disponible pour préparer une affectation.')
    expect(host.textContent).toContain('Aucune classe n’est disponible pour préparer une affectation.')
  })

  it('does not describe an assignment API error as an empty assignment list', async () => {
    mockListAssignments.mockRejectedValue(new ApiError(503, 'unavailable'))

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()

    expect(host.querySelector('[role="alert"]')?.textContent).toContain('Les donnees d inscription ne peuvent pas etre chargees.')
    expect(host.textContent).not.toContain('Aucune affectation n’est enregistrée pour cet élève.')
  })

  it('does not describe a failed year request as an empty year list', async () => {
    mockListYears.mockRejectedValue(new ApiError(503, 'unavailable'))

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()

    expect(host.querySelector('[role="alert"]')?.textContent).toBe('Les donnees d inscription ne peuvent pas etre chargees.')
    expect(host.textContent).not.toContain('Aucune année scolaire n’est configurée.')
  })

  it('renders actions according to assignment status (DRAFT shows Activer & Annuler, ACTIVE shows Cloturer, terminal shows no actions)', async () => {
    const assignments: StudentAssignment[] = [
      { id: 'a-draft', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', academic_option_id: null, status: 'DRAFT' },
      { id: 'a-active', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', academic_option_id: null, status: 'ACTIVE' },
      { id: 'a-closed', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', academic_option_id: null, status: 'CLOSED' },
      { id: 'a-cancelled', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', academic_option_id: null, status: 'CANCELLED' },
    ]
    mockListAssignments.mockResolvedValue(assignments)

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()

    const listItems = host.querySelectorAll('section[aria-labelledby="assignment-title"] ul li')
    expect(listItems).toHaveLength(4)

    // a-draft: buttons Activer & Annuler
    const draftItem = listItems[0]
    expect(draftItem.textContent).toContain('Affectation a-draft: DRAFT')
    const draftButtons = draftItem.querySelectorAll('button')
    expect(draftButtons).toHaveLength(2)
    expect(draftButtons[0].textContent).toBe('Activer')
    expect(draftButtons[1].textContent).toBe('Annuler')

    // a-active: button Cloturer
    const activeItem = listItems[1]
    expect(activeItem.textContent).toContain('Affectation a-active: ACTIVE')
    const activeButtons = activeItem.querySelectorAll('button')
    expect(activeButtons).toHaveLength(1)
    expect(activeButtons[0].textContent).toBe('Cloturer')

    // a-closed: no buttons
    const closedItem = listItems[2]
    expect(closedItem.textContent).toContain('Affectation a-closed: CLOSED')
    expect(closedItem.querySelectorAll('button')).toHaveLength(0)

    // a-cancelled: no buttons
    const cancelledItem = listItems[3]
    expect(cancelledItem.textContent).toContain('Affectation a-cancelled: CANCELLED')
    expect(cancelledItem.querySelectorAll('button')).toHaveLength(0)
  })

  it('successfully activates a draft assignment and reloads the list', async () => {
    const initialAssignments: StudentAssignment[] = [
      { id: 'a1', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', academic_option_id: null, status: 'DRAFT' },
    ]
    const updatedAssignments: StudentAssignment[] = [
      { id: 'a1', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', academic_option_id: null, status: 'ACTIVE' },
    ]
    mockListAssignments.mockResolvedValueOnce(initialAssignments).mockResolvedValueOnce(updatedAssignments)
    mockChangeStatus.mockResolvedValue(updatedAssignments[0])

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()

    const activateBtn = host.querySelector('section[aria-labelledby="assignment-title"] ul li button') as HTMLButtonElement
    expect(activateBtn.textContent).toBe('Activer')

    await act(async () => {
      activateBtn.click()
      await Promise.resolve()
      await Promise.resolve()
    })

    expect(mockChangeStatus).toHaveBeenCalledWith('a1', 'activate')
    expect(mockListAssignments).toHaveBeenCalledTimes(2)
    await settle()
    expect(host.textContent).toContain('Affectation a1: ACTIVE')
  })

  it('successfully cancels a draft assignment', async () => {
    const initialAssignments: StudentAssignment[] = [
      { id: 'a1', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', academic_option_id: null, status: 'DRAFT' },
    ]
    const updatedAssignments: StudentAssignment[] = [
      { id: 'a1', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', academic_option_id: null, status: 'CANCELLED' },
    ]
    mockListAssignments.mockResolvedValueOnce(initialAssignments).mockResolvedValueOnce(updatedAssignments)
    mockChangeStatus.mockResolvedValue(updatedAssignments[0])

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()

    const buttons = host.querySelectorAll('section[aria-labelledby="assignment-title"] ul li button')
    const cancelBtn = buttons[1] as HTMLButtonElement
    expect(cancelBtn.textContent).toBe('Annuler')

    await act(async () => {
      cancelBtn.click()
      await Promise.resolve()
      await Promise.resolve()
    })

    expect(mockChangeStatus).toHaveBeenCalledWith('a1', 'cancel')
    expect(mockListAssignments).toHaveBeenCalledTimes(2)
    await settle()
    expect(host.textContent).toContain('Affectation a1: CANCELLED')
  })

  it('successfully closes an active assignment', async () => {
    const initialAssignments: StudentAssignment[] = [
      { id: 'a1', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', academic_option_id: null, status: 'ACTIVE' },
    ]
    const updatedAssignments: StudentAssignment[] = [
      { id: 'a1', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', academic_option_id: null, status: 'CLOSED' },
    ]
    mockListAssignments.mockResolvedValueOnce(initialAssignments).mockResolvedValueOnce(updatedAssignments)
    mockChangeStatus.mockResolvedValue(updatedAssignments[0])

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()

    const closeBtn = host.querySelector('section[aria-labelledby="assignment-title"] ul li button') as HTMLButtonElement
    expect(closeBtn.textContent).toBe('Cloturer')

    await act(async () => {
      closeBtn.click()
      await Promise.resolve()
      await Promise.resolve()
    })

    expect(mockChangeStatus).toHaveBeenCalledWith('a1', 'close')
    expect(mockListAssignments).toHaveBeenCalledTimes(2)
    await settle()
    expect(host.textContent).toContain('Affectation a1: CLOSED')
  })

  it('displays HTTP 409 conflict detail message properly', async () => {
    const initialAssignments: StudentAssignment[] = [
      { id: 'a1', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', academic_option_id: null, status: 'DRAFT' },
    ]
    mockListAssignments.mockResolvedValue(initialAssignments)
    mockChangeStatus.mockRejectedValue(new ApiError(409, 'Une affectation active existe deja pour cet eleve et cette annee.'))

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()

    const activateBtn = host.querySelector('section[aria-labelledby="assignment-title"] ul li button') as HTMLButtonElement

    await act(async () => {
      activateBtn.click()
      await Promise.resolve()
      await Promise.resolve()
    })

    await settle()
    const alert = host.querySelector('p[role="alert"]')
    expect(alert).not.toBeNull()
    expect(alert?.textContent).toBe('Une affectation active existe deja pour cet eleve et cette annee.')
  })

  it('displays a generic error message on network or server error', async () => {
    const initialAssignments: StudentAssignment[] = [
      { id: 'a1', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', academic_option_id: null, status: 'DRAFT' },
    ]
    mockListAssignments.mockResolvedValue(initialAssignments)
    mockChangeStatus.mockRejectedValue(new Error('Network failure'))

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()

    const activateBtn = host.querySelector('section[aria-labelledby="assignment-title"] ul li button') as HTMLButtonElement

    await act(async () => {
      activateBtn.click()
      await Promise.resolve()
      await Promise.resolve()
    })

    await settle()
    const alert = host.querySelector('p[role="alert"]')
    expect(alert?.textContent).toBe('Les donnees d inscription ne peuvent pas etre chargees.')
  })

  it('displays activation errors instead of creating an unhandled rejection', async () => {
    mockListYears.mockResolvedValue([{ ...defaultYears[0], status: 'DRAFT' }])
    mockActivateYear.mockRejectedValue(new ApiError(409, 'Une autre annee est deja active dans cet etablissement.'))

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()

    const activateButton = host.querySelector('section[aria-labelledby="academic-year-title"] ul button') as HTMLButtonElement
    await act(async () => {
      activateButton.click()
      await Promise.resolve()
      await Promise.resolve()
    })

    expect(host.querySelector('p[role="alert"]')?.textContent).toBe('Une autre annee est deja active dans cet etablissement.')
  })

  it('disables the button and prevents double submissions while an action is in progress', async () => {
    const initialAssignments: StudentAssignment[] = [
      { id: 'a1', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', academic_option_id: null, status: 'DRAFT' },
    ]
    mockListAssignments.mockResolvedValue(initialAssignments)

    let resolveAction!: (val: StudentAssignment) => void
    const pendingPromise = new Promise<StudentAssignment>((resolve) => {
      resolveAction = resolve
    })
    mockChangeStatus.mockReturnValue(pendingPromise)

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()

    const activateBtn = host.querySelector('section[aria-labelledby="assignment-title"] ul li button') as HTMLButtonElement
    expect(activateBtn.disabled).toBe(false)

    // Trigger action without awaiting completion immediately
    await act(async () => {
      activateBtn.click()
    })

    // Button should now be disabled with in-progress label
    expect(activateBtn.disabled).toBe(true)
    expect(activateBtn.textContent).toBe('Activation...')

    // Clicking while in progress does not call the service again
    activateBtn.click()
    expect(mockChangeStatus).toHaveBeenCalledTimes(1)

    // Complete the action
    await act(async () => {
      resolveAction({ ...initialAssignments[0], status: 'ACTIVE' })
      await Promise.resolve()
      await Promise.resolve()
    })
  })

  it('disables actions on other assignments while one status change is pending', async () => {
    const initialAssignments: StudentAssignment[] = [
      { id: 'a1', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', academic_option_id: null, status: 'DRAFT' },
      { id: 'a2', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c2', academic_option_id: null, status: 'DRAFT' },
    ]
    mockListAssignments.mockResolvedValue(initialAssignments)

    let resolveAction!: (val: StudentAssignment) => void
    mockChangeStatus.mockReturnValue(new Promise<StudentAssignment>((resolve) => {
      resolveAction = resolve
    }))

    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()

    const actionButtons = Array.from(
      host.querySelectorAll('section[aria-labelledby="assignment-title"] ul li button'),
    ) as HTMLButtonElement[]
    expect(actionButtons).toHaveLength(4)

    await act(async () => {
      actionButtons[0].click()
    })

    expect(mockChangeStatus).toHaveBeenCalledTimes(1)
    expect(actionButtons.every((button) => button.disabled)).toBe(true)

    await act(async () => {
      resolveAction({ ...initialAssignments[0], status: 'ACTIVE' })
      await Promise.resolve()
      await Promise.resolve()
    })
  })

  it('promotes only with a recorded and validated annual decision', async () => {
    const sourceYear: AcademicYear = {
      id: 'y0', label: '2025-2026', start_date: '2025-09-01', end_date: '2026-07-31', status: 'CLOSED',
    }
    const activeAssignment: StudentAssignment = {
      id: 'source-1', student_id: 's1', academic_year_id: 'y0', academic_class_id: 'c1',
      academic_option_id: null, status: 'ACTIVE',
    }
    mockListYears.mockResolvedValue([sourceYear, ...defaultYears])
    mockListOptions.mockResolvedValue([{ id: 'option-1', name: 'Sciences', code: 'SCI', active: true }])
    mockListClassOptions.mockResolvedValue([{ id: 'class-option-1', academic_class_id: 'c1', academic_option_id: 'option-1', active: true }])
    mockListAssignments.mockResolvedValue([activeAssignment])
    mockGetAnnualReview.mockResolvedValue({
      year_closed: true, calendars: [{ id: 'calendar-1', name: 'Année scolaire' }],
      review: {
        id: 'review-1', student_id: 's1', academic_year_id: 'y0',
        academic_calendar_id: 'calendar-1', revision: 2, decision: 'ADMITTED',
        reason: 'Décision du conseil de classe', source_records: [['period-1', 2]], status: 'VALIDATED',
      },
    })
    mockPromoteStudent.mockResolvedValue({ ...activeAssignment, id: 'target-1', academic_year_id: 'y1' })
    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()
    const button = Array.from(host.querySelectorAll('button'))
      .find((item) => item.textContent?.includes('Confirmer le passage')) as HTMLButtonElement
    expect(button).not.toBeNull()
    expect(button.disabled).toBe(true)
    const optionSelect = Array.from(host.querySelectorAll('label'))
      .find((label) => label.textContent?.includes('Option scolaire'))
      ?.querySelector('select') as HTMLSelectElement
    await act(async () => {
      const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value')?.set
      setter?.call(optionSelect, 'option-1')
      optionSelect.dispatchEvent(new Event('change', { bubbles: true }))
    })
    expect(button.disabled).toBe(false)
    await act(async () => {
      button.click()
      await Promise.resolve()
      await Promise.resolve()
    })
    expect(mockPromoteStudent).toHaveBeenCalledWith({
      source_assignment_id: 'source-1', annual_review_id: 'review-1',
      target_year_id: 'y1', target_class_id: 'c1',
      target_option_id: 'option-1',
    })
    expect(host.textContent).toContain('Passage de classe enregistré')
  })
})

describe('Annual promotion guard', () => {
  beforeEach(() => {
    mockListYears.mockResolvedValue(defaultYears)
    mockListStudents.mockResolvedValue(defaultStudents)
    mockGetAnnualReview.mockResolvedValue({ year_closed: false, calendars: [], review: null })
    mockListClasses.mockResolvedValue(defaultClasses)
    mockListOptions.mockResolvedValue([])
    mockListClassOptions.mockResolvedValue([])
    mockListAssignments.mockResolvedValue([])
    mockListEnrollments.mockResolvedValue([])
    mockCreateEnrollment.mockResolvedValue({ id: 'e-new', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', enrollment_date: '2026-09-01', end_date: null, status: 'ACTIVE', previous_establishment: null, previous_class: null, transfer_reason: null })
    mockTransferEnrollment.mockResolvedValue({ id: 'e2', student_id: 's1', academic_year_id: 'y1', academic_class_id: 'c1', enrollment_date: '2026-09-01', end_date: null, status: 'ACTIVE', previous_establishment: null, previous_class: null, transfer_reason: null })
    host = document.createElement('div')
    document.body.append(host)
    root = createRoot(host)
  })

  afterEach(() => {
    act(() => root.unmount())
    host.remove()
    vi.resetAllMocks()
  })

  it('requires an explicit validated council decision before promotion', async () => {
    const sourceAssignment: StudentAssignment = {
      id: 'source-1', student_id: 's1', academic_year_id: 'y0',
      academic_class_id: 'c1', academic_option_id: null, status: 'ACTIVE',
    }
    mockListYears.mockResolvedValue([
      { id: 'y0', label: '2025-2026', start_date: '2025-09-01', end_date: '2026-07-31', status: 'CLOSED' },
      ...defaultYears,
    ])
    mockListAssignments.mockResolvedValue([sourceAssignment])
    mockGetAnnualReview.mockResolvedValue({
      year_closed: true, calendars: [{ id: 'calendar-1', name: 'Année scolaire' }],
      review: {
        id: 'review-1', student_id: 's1', academic_year_id: 'y0',
        academic_calendar_id: 'calendar-1', revision: 1, decision: 'ADMITTED',
        reason: 'Décision en attente', source_records: [['period-1', 1]], status: 'PREPARED',
      },
    })
    act(() => root.render(createElement(EnrollmentsPage)))
    await settle()
    expect(host.textContent).toContain('Valider la décision annuelle')
    expect(Array.from(host.querySelectorAll('button')).some(
      (button) => button.textContent?.includes('Confirmer le passage'),
    )).toBe(false)
    expect(mockPromoteStudent).not.toHaveBeenCalled()
  })
})
