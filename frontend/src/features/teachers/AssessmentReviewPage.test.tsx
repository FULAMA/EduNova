// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, expect, it, vi } from 'vitest'

import AssessmentReviewPage from './AssessmentReviewPage'
import { listAcademicClasses } from '../classes/classes.service'
import { listAcademicPeriods, listSubjects } from '../academic-catalogues/academic-catalogue.service'
import { listAcademicYears } from '../enrollments/enrollment.service'
import { consolidateAssessments, correctAssessmentGrade, listAssessmentGrades, listAssessmentsForReview, publishAssessment } from './assessment.service'

vi.mock('../classes/classes.service', () => ({ listAcademicClasses: vi.fn() }))
vi.mock('../academic-catalogues/academic-catalogue.service', () => ({ listAcademicPeriods: vi.fn(), listSubjects: vi.fn() }))
vi.mock('../enrollments/enrollment.service', () => ({ listAcademicYears: vi.fn() }))
vi.mock('./assessment.service', () => ({
  consolidateAssessments: vi.fn(), correctAssessmentGrade: vi.fn(), listAssessmentGrades: vi.fn(), listAssessmentsForReview: vi.fn(),
  publishAssessment: vi.fn(), requestAssessmentChanges: vi.fn(),
}))

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true
let root: Root | undefined
let host: HTMLDivElement

afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  vi.resetAllMocks()
})

it('lets direction review and publish submitted notes, then consolidate published assessments', async () => {
  vi.mocked(listAcademicYears).mockResolvedValue([{ id: 'year-1', label: '2026-2027', start_date: '2026-09-01', end_date: '2027-06-30', status: 'ACTIVE' }])
  vi.mocked(listAcademicClasses).mockResolvedValue([{ id: 'class-1', name: '6e', active: true }])
  vi.mocked(listSubjects).mockResolvedValue([{ id: 'subject-1', name: 'Mathématiques', code: 'MATH', coefficient: 2, active: true }])
  vi.mocked(listAcademicPeriods).mockResolvedValue([{ id: 'period-1', name: 'Trimestre 1', start_date: '2026-09-01', end_date: '2026-12-20', academic_year_id: 'year-1' }])
  const submittedAssessment = {
    id: 'assessment-1', title: 'Interrogation 1', assessment_type: 'QUIZ', assessment_date: '2026-10-12',
    maximum_score: 20, weight: 1, status: 'DRAFT', review_status: 'SUBMITTED', version: 2,
    grades_count: 1, review_note: null,
  } as const
  vi.mocked(listAssessmentsForReview)
    .mockResolvedValueOnce([submittedAssessment])
    .mockResolvedValue([{ ...submittedAssessment, status: 'PUBLISHED', review_status: 'APPROVED', version: 3 }])
  vi.mocked(listAssessmentGrades).mockResolvedValue([{
    id: 'grade-1', student_id: 'student-1', score: 16, feedback: null, version: 1,
    first_name: 'Amina', last_name: 'Kabila', registration_number: 'EDU-001',
  }])
  vi.mocked(publishAssessment).mockResolvedValue({})
  vi.mocked(correctAssessmentGrade).mockResolvedValue({})
  vi.mocked(consolidateAssessments).mockResolvedValue({ consolidated: 1, unchanged: 0 })

  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
  await act(async () => root?.render(createElement(AssessmentReviewPage)))
  await act(async () => { await Promise.resolve(); await Promise.resolve(); await Promise.resolve() })

  expect(host.textContent).toContain('Interrogation 1')
  expect(host.textContent).toContain('À vérifier')
  const openButton = Array.from(host.querySelectorAll('button')).find((button) => button.textContent === 'Vérifier')
  await act(async () => { openButton?.click(); await Promise.resolve() })
  expect(host.textContent).toContain('Kabila Amina')
  const publishButton = Array.from(host.querySelectorAll('button')).find((button) => button.textContent === 'Publier les notes')
  await act(async () => { publishButton?.click(); await Promise.resolve(); await Promise.resolve() })
  expect(publishAssessment).toHaveBeenCalledWith('assessment-1', 2)
  expect(host.textContent).toContain('Évaluation publiée')

  const detailsButton = Array.from(host.querySelectorAll('button')).find((button) => button.textContent === 'Détails')
  await act(async () => { detailsButton?.click(); await Promise.resolve() })
  const scoreInput = Array.from(host.querySelectorAll('input[type="number"]'))[0] as HTMLInputElement
  const reasonInput = Array.from(host.querySelectorAll('input')).find((input) => input.getAttribute('maxlength') === '1000') as HTMLInputElement
  await act(async () => {
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set
    setter?.call(scoreInput, '17'); scoreInput.dispatchEvent(new Event('input', { bubbles: true }))
    setter?.call(reasonInput, 'Erreur de transcription'); reasonInput.dispatchEvent(new Event('input', { bubbles: true }))
  })
  const correctButton = Array.from(host.querySelectorAll('button')).find((button) => button.textContent === 'Corriger après publication')
  await act(async () => { correctButton?.click(); await Promise.resolve(); await Promise.resolve() })
  expect(correctAssessmentGrade).toHaveBeenCalledWith('assessment-1', 'student-1', {
    score: 17, expected_version: 1, reason: 'Erreur de transcription',
  })
  expect(host.textContent).toContain('Relancez la consolidation')

  const consolidateButton = Array.from(host.querySelectorAll('button')).find((button) => button.textContent === 'Consolider les évaluations publiées')
  expect((consolidateButton as HTMLButtonElement | undefined)?.disabled).toBe(false)
  await act(async () => { consolidateButton?.click(); await Promise.resolve() })
  expect(consolidateAssessments).toHaveBeenCalledWith({
    academic_class_id: 'class-1', academic_year_id: 'year-1',
    subject_id: 'subject-1', academic_period_id: 'period-1',
  })
  expect(host.textContent).toContain('1 dossier(s) mis à jour')
})
