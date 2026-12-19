// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { listAcademicYears } from '../enrollments/enrollment.service'
import { listAcademicStructures } from './academic-structure.service'
import {
  activateAcademicPolicy, archiveAcademicPolicy, createAcademicPolicy, listAcademicPolicies, updateAcademicPolicy,
} from './academic-policy.service'
import { AcademicPolicySection } from './AcademicPolicySection'

vi.mock('../enrollments/enrollment.service', () => ({ listAcademicYears: vi.fn() }))
vi.mock('./academic-structure.service', () => ({ listAcademicStructures: vi.fn() }))
vi.mock('./academic-policy.service', () => ({
  listAcademicPolicies: vi.fn(), createAcademicPolicy: vi.fn(),
  activateAcademicPolicy: vi.fn(), archiveAcademicPolicy: vi.fn(), updateAcademicPolicy: vi.fn(),
}))
;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const mockPolicies = vi.mocked(listAcademicPolicies)
const mockYears = vi.mocked(listAcademicYears)
const mockStructures = vi.mocked(listAcademicStructures)
const mockCreate = vi.mocked(createAcademicPolicy)
const mockArchive = vi.mocked(archiveAcademicPolicy)
const mockUpdate = vi.mocked(updateAcademicPolicy)
let root: Root
let host: HTMLDivElement

async function settle() {
  await act(async () => { await Promise.resolve(); await Promise.resolve(); await Promise.resolve() })
}
function render() { act(() => root.render(createElement(AcademicPolicySection))) }

const policy = {
  id: 'policy-1', name: 'Politique école', version: 1, scope_type: 'SCHOOL' as const,
  scope_id: null, status: 'ACTIVE' as const, evaluation_mode: 'NUMERIC' as const,
  grading_scale: 20, passing_average: 10, minimum_subject_average: 8,
  max_failed_subjects: 2, rounding_precision: 2, competency_levels: [],
  effective_from: '2026-09-01', effective_to: null,
}

describe('AcademicPolicySection', () => {
  beforeEach(() => {
    host = document.createElement('div'); document.body.append(host); root = createRoot(host)
    mockPolicies.mockResolvedValue([policy])
    mockYears.mockResolvedValue([{ id: 'year-1', label: '2026-2027', start_date: '2026-09-01', end_date: '2027-06-30', status: 'ACTIVE' }])
    mockStructures.mockResolvedValue([{
      id: 'structure-1', tenant_id: 'tenant-1', name: 'Structure active', version: 1,
      status: 'ACTIVE', template_key: null, template_version: null,
      created_at: '', updated_at: '', nodes: [{
        id: 'grade-1', tenant_id: 'tenant-1', profile_id: 'structure-1',
        parent_node_id: null, node_type: 'GRADE', code: 'G1', name: '1re année',
        sort_order: 1, duration_years: null, official_reference: null,
        reference_status: 'CUSTOM', metadata: {},
      }],
    }])
  })
  afterEach(() => { act(() => root.unmount()); host.remove(); vi.resetAllMocks() })

  it('shows scope, version, status and lets the administrator archive an active policy', async () => {
    mockArchive.mockResolvedValue({ ...policy, status: 'ARCHIVED' })
    render(); await settle()
    expect(host.textContent).toContain('Évaluation et notation')
    expect(host.textContent).toContain('Politique école · v1')
    expect(host.textContent).toContain('Active')
    const archive = [...host.querySelectorAll('button')].find((button) => button.textContent === 'Archiver') as HTMLButtonElement
    await act(async () => { archive.click(); await Promise.resolve(); await Promise.resolve() })
    expect(mockArchive).toHaveBeenCalledWith('policy-1')
    expect(host.textContent).toContain('a été archivée')
  })

  it('lets administrators edit a draft without changing its scope or version', async () => {
    const draft = { ...policy, status: 'DRAFT' as const, name: 'Brouillon à corriger' }
    mockPolicies.mockResolvedValue([draft])
    mockUpdate.mockResolvedValue({ ...draft, name: 'Brouillon corrigé', grading_scale: 100, passing_average: 50, minimum_subject_average: 40, max_failed_subjects: 1 })
    render(); await settle()
    const edit = [...host.querySelectorAll('button')].find((button) => button.textContent === 'Modifier') as HTMLButtonElement
    await act(async () => { edit.click() })
    expect(host.textContent).toContain('Modification du brouillon v1')
    const name = [...host.querySelectorAll('label')].find((item) => item.textContent?.startsWith('Nom de la politique'))?.querySelector('input') as HTMLInputElement
    expect(name.value).toBe('Brouillon à corriger')
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set
    await act(async () => {
      setter?.call(name, 'Brouillon corrigé')
      name.dispatchEvent(new Event('input', { bubbles: true }))
      const save = [...host.querySelectorAll('button')].find((button) => button.textContent === 'Enregistrer les modifications') as HTMLButtonElement
      save.click(); await Promise.resolve(); await Promise.resolve(); await Promise.resolve()
    })
    expect(mockUpdate).toHaveBeenCalledWith('policy-1', expect.objectContaining({
      name: 'Brouillon corrigé', scope_type: 'SCHOOL', scope_id: null,
    }))
    expect(host.textContent).toContain('Brouillon v1 mis à jour')
  })

  it('creates a school numeric policy as a draft without silently activating it', async () => {
    mockPolicies.mockResolvedValueOnce([]).mockResolvedValueOnce([])
    mockCreate.mockResolvedValue({ ...policy, id: 'draft-2', name: 'Barème cent', status: 'DRAFT', version: 1, grading_scale: 100, passing_average: 50, minimum_subject_average: 40, max_failed_subjects: 1, rounding_precision: 1 })
    render(); await settle()
    const field = (label: string) => [...host.querySelectorAll('label')].find((item) => item.textContent?.startsWith(label))?.querySelector('input,select') as HTMLInputElement
    await act(async () => {
      const setValue = (element: HTMLInputElement, value: string) => {
        const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set
        setter?.call(element, value)
        element.dispatchEvent(new Event('input', { bubbles: true }))
        element.dispatchEvent(new Event('change', { bubbles: true }))
      }
      setValue(field('Nom de la politique'), 'Barème cent')
      setValue(field('Échelle de notation'), '100')
      setValue(field('Moyenne de passage'), '50')
      setValue(field('Seuil minimum par matière'), '40')
      setValue(field('Nombre maximal de matières échouées'), '1')
      setValue(field('Précision d’arrondi'), '1')
    })
    const submit = [...host.querySelectorAll('button')].find((button) => button.textContent === 'Créer le brouillon') as HTMLButtonElement
    await act(async () => { submit.click(); await Promise.resolve(); await Promise.resolve(); await Promise.resolve() })
    expect(mockCreate).toHaveBeenCalledWith(expect.objectContaining({
      name: 'Barème cent', scope_type: 'SCHOOL', scope_id: null,
      evaluation_mode: 'NUMERIC', grading_scale: 100, passing_average: 50,
      minimum_subject_average: 40, max_failed_subjects: 1, rounding_precision: 1,
    }))
    expect(host.textContent).toContain('Brouillon v1 créé')
    expect(mockCreate).toHaveBeenCalledTimes(1)
    expect(vi.mocked(activateAcademicPolicy)).not.toHaveBeenCalled()
  })
})
