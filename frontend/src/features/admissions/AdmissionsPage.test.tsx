// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { CurrentUserContext } from '../auth/components/current-user.context'
import type { AuthenticatedUser } from '../auth/services/auth.service'
import {
  getAdmissionHistory,
  getAdmissionOptions,
  getAdmissionPolicy,
  listAdmissionApplications,
  listAdmissionDocumentRules,
  listAdmissionDocuments,
  startAdmissionReview,
  type AdmissionApplication,
  type AdmissionPolicy,
} from './admission.service'
import AdmissionsPage from './AdmissionsPage'

vi.mock('./admission.service', () => ({
  cancelAdmission: vi.fn(), convertAdmission: vi.fn(), createAdmissionApplication: vi.fn(),
  decideAdmission: vi.fn(), downloadAdmissionDocument: vi.fn(), expireOverdueAdmissions: vi.fn(),
  getAdmissionHistory: vi.fn(), getAdmissionOptions: vi.fn(), getAdmissionPolicy: vi.fn(),
  listAdmissionApplications: vi.fn(), listAdmissionDocumentRules: vi.fn(), listAdmissionDocuments: vi.fn(),
  prepareAdmissionDecision: vi.fn(), requestAdmissionComplement: vi.fn(), resolveAdmissionIdentity: vi.fn(),
  resumeAdmissionReview: vi.fn(), saveAdmissionPolicy: vi.fn(), startAdmissionReview: vi.fn(),
  submitAdmissionApplication: vi.fn(), updateAdmissionApplication: vi.fn(), updateAdmissionDocument: vi.fn(),
  uploadAdmissionDocument: vi.fn(),
}))
vi.mock('../classes/classes.service', () => ({ listAcademicClasses: vi.fn().mockResolvedValue([]) }))
vi.mock('../enrollments/enrollment.service', () => ({ listAcademicYears: vi.fn().mockResolvedValue([]) }))

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const secretary: AuthenticatedUser = {
  id: 'secretary-1', email: 'secretary@example.test', role: 'SECRETARIAT',
  is_active: true, two_factor_enabled: false,
}
const policy: AdmissionPolicy = {
  tenant_id: 'tenant-1', version: 1, required_fields: ['guardian_name'],
  document_rules: [{ category: 'Acte', required: true, mime_types: ['application/pdf'], max_bytes: 1024 * 1024 }],
  allowed_year_ids: ['year-1'], allowed_class_ids: ['class-1'], review_days: 10,
  complement_days: 5, expiration_days: null, created_by: 'admin-1', created_at: '2026-12-18T07:00:00Z',
}
const application: AdmissionApplication = {
  id: 'application-1', tenant_id: 'tenant-1', first_name: 'Aline', last_name: 'Mbuyi',
  candidate_data: { guardian_name: 'Jean Mbuyi' }, target_year_id: 'year-1',
  target_class_id: 'class-1', target_option_id: null, status: 'SUBMITTED', created_by: 'secretary-1',
  updated_by: 'secretary-1', created_at: '2026-12-18T07:00:00Z', updated_at: '2026-12-18T07:00:00Z',
  version: 2, submitted_at: '2026-12-18T07:00:00Z', review_due_at: null, complement_due_at: null,
  reviewer_id: null, decision_by: null, decision_at: null, decision_reason: null, policy_version: 1,
  matched_student_id: null, create_new_confirmed_by: null, duplicate_resolution_reason: null,
  converted_student_id: null, converted_enrollment_id: null, converted_assignment_id: null, converted_at: null,
}

let root: Root | undefined
let host: HTMLDivElement

async function flush() {
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)) })
}
function button(label: string) {
  return [...host.querySelectorAll('button')].find((item) => item.textContent?.trim() === label)
}
async function render(role = 'SECRETARIAT') {
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
  act(() => root?.render(createElement(CurrentUserContext.Provider, {
    value: { ...secretary, role },
  }, createElement(AdmissionsPage))))
  await flush()
}

beforeEach(() => {
  vi.mocked(getAdmissionPolicy).mockResolvedValue(policy)
  vi.mocked(getAdmissionOptions).mockResolvedValue({
    years: [{ id: 'year-1', label: '2026–2027' }],
    classes: [{ id: 'class-1', name: '7e année', options: [] }],
  })
  vi.mocked(listAdmissionApplications).mockResolvedValue([application])
  vi.mocked(listAdmissionDocuments).mockResolvedValue([])
  vi.mocked(listAdmissionDocumentRules).mockResolvedValue(policy.document_rules)
  vi.mocked(getAdmissionHistory).mockResolvedValue([])
  vi.mocked(startAdmissionReview).mockResolvedValue({ ...application, status: 'UNDER_REVIEW', version: 3 })
})
afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  root = undefined
  vi.clearAllMocks()
})

describe('AdmissionsPage', () => {
  it('lets the secretariat inspect a dossier and begin review without exposing decision controls', async () => {
    await render()
    expect(host.textContent).toContain('Aline Mbuyi')
    expect(host.textContent).toContain('À examiner')
    expect(host.textContent).not.toContain('Règles d’admission')
    expect(button('Accepter')).toBeUndefined()
    expect(button('Refuser')).toBeUndefined()
    expect(button('Créer l’élève et son inscription')).toBeUndefined()

    await act(async () => button('Commencer l’examen')?.click())
    await flush()
    expect(startAdmissionReview).toHaveBeenCalledWith('application-1', 2)
    expect(host.textContent).toContain('Examen commencé.')
  })

  it('loads the tenant admission options for candidate forms without calling the protected catalogues', async () => {
    await render()
    expect(getAdmissionOptions).toHaveBeenCalledOnce()
    const yearSelect = [...host.querySelectorAll('select')].find((item) => item.closest('label')?.textContent?.includes('Année scolaire'))
    const classSelect = [...host.querySelectorAll('select')].find((item) => item.closest('label')?.textContent?.includes('Classe'))
    expect(yearSelect?.textContent).toContain('2026–2027')
    expect(classSelect?.textContent).toContain('7e année')
    expect(host.textContent).toContain('Filtrer par statut')
  })

  it('loads a selected draft into the form and clears it when starting a new application', async () => {
    vi.mocked(listAdmissionApplications).mockResolvedValueOnce([{
      ...application, status: 'DRAFT', version: 1,
    }])
    await render()

    const candidateInputs = host.querySelectorAll('.admissions__candidate-form input')
    expect((candidateInputs[0] as HTMLInputElement).value).toBe('Aline')
    expect((candidateInputs[1] as HTMLInputElement).value).toBe('Mbuyi')

    await act(async () => button('Nouvelle')?.click())
    expect((candidateInputs[0] as HTMLInputElement).value).toBe('')
    expect((candidateInputs[1] as HTMLInputElement).value).toBe('')
    expect(host.textContent).toContain('Choisissez un dossier')
  })
})
