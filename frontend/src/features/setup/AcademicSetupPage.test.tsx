// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { listAcademicCalendars, listAcademicPeriods, listSubjects } from '../academic-catalogues/academic-catalogue.service'
import { listAcademicYears } from '../enrollments/enrollment.service'
import { listAcademicClasses, listAcademicOptions } from '../classes/classes.service'
import {
  deleteAcademicStructureNode,
  listAcademicClassStructureAssignments,
  listAcademicStructures,
  updateAcademicStructureNode,
} from './academic-structure.service'
import { listAcademicPolicies } from './academic-policy.service'
import AcademicSetupPage from './AcademicSetupPage'

vi.mock('../academic-catalogues/academic-catalogue.service', () => ({
  listAcademicCalendars: vi.fn(),
  listAcademicPeriods: vi.fn(),
  listSubjects: vi.fn(),
}))
vi.mock('../enrollments/enrollment.service', () => ({
  listAcademicYears: vi.fn(),
}))
vi.mock('../classes/classes.service', () => ({
  listAcademicClasses: vi.fn(),
  listAcademicOptions: vi.fn(),
}))
vi.mock('./academic-policy.service', () => ({ listAcademicPolicies: vi.fn() }))
vi.mock('./academic-structure.service', () => ({
  listAcademicStructures: vi.fn(),
  listAcademicClassStructureAssignments: vi.fn(),
  createAcademicStructure: vi.fn(),
  addAcademicStructureNode: vi.fn(),
  activateAcademicStructure: vi.fn(),
  assignClassToAcademicGrade: vi.fn(),
  updateAcademicStructureNode: vi.fn(),
  deleteAcademicStructureNode: vi.fn(),
}))

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const mockYears = vi.mocked(listAcademicYears)
const mockCalendars = vi.mocked(listAcademicCalendars)
const mockPeriods = vi.mocked(listAcademicPeriods)
const mockClasses = vi.mocked(listAcademicClasses)
const mockSubjects = vi.mocked(listSubjects)
const mockOptions = vi.mocked(listAcademicOptions)
const mockStructures = vi.mocked(listAcademicStructures)
const mockStructureAssignments = vi.mocked(listAcademicClassStructureAssignments)
const mockDeleteStructureNode = vi.mocked(deleteAcademicStructureNode)
const mockUpdateStructureNode = vi.mocked(updateAcademicStructureNode)

let root: Root
let host: HTMLDivElement

async function settle() {
  await act(async () => {
    await Promise.resolve()
    await Promise.resolve()
    await Promise.resolve()
  })
}

function renderPage() {
  act(() => root.render(createElement(MemoryRouter, null, createElement(AcademicSetupPage))))
}

function configureReadyState() {
  mockYears.mockResolvedValue([{
    id: 'year-1', label: '2026-2027', start_date: '2026-09-01',
    end_date: '2027-06-30', status: 'ACTIVE',
  }])
  mockCalendars.mockResolvedValue([{
    id: 'calendar-1', tenant_id: 'tenant-1', name: 'Calendrier général',
    description: null, is_active: true,
  }])
  mockPeriods.mockResolvedValue([{
    id: 'period-1', name: 'Trimestre 1', start_date: '2026-09-01',
    end_date: '2026-12-20', academic_year_id: 'year-1',
    academic_calendar_id: 'calendar-1',
  }])
  mockClasses.mockResolvedValue([{ id: 'class-1', name: '6e', active: true }])
  mockSubjects.mockResolvedValue([{
    id: 'subject-1', name: 'Mathématiques', code: 'MATH',
    coefficient: 2, active: true,
  }])
  mockOptions.mockResolvedValue([])
  vi.mocked(listAcademicPolicies).mockResolvedValue([])
  mockStructures.mockResolvedValue([{
    id: 'structure-1', tenant_id: 'tenant-1', name: 'Structure active',
    version: 1, status: 'ACTIVE', template_key: null, template_version: null,
    created_at: '2026-01-01T00:00:00', updated_at: '2026-01-01T00:00:00', nodes: [],
  }])
  mockStructureAssignments.mockResolvedValue([])
}

describe('AcademicSetupPage', () => {
  beforeEach(() => {
    configureReadyState()
    host = document.createElement('div')
    document.body.append(host)
    root = createRoot(host)
  })

  afterEach(() => {
    act(() => root.unmount())
    host.remove()
    vi.resetAllMocks()
  })

  it('shows 100% when all required resources exist even if options are unused', async () => {
    renderPage()
    await settle()

    expect(host.textContent).toContain('Configuration académique prête')
    expect(host.textContent).toContain('Structure scolaire')
    expect(host.textContent).toContain('Modèle de référence RDC (modifiable)')
    expect(host.querySelector('[role="progressbar"]')?.getAttribute('aria-valuenow')).toBe('100')
    expect(host.textContent).toContain('Options et filières')
    expect(host.textContent).toContain('Facultatif')
    expect(host.textContent).toContain('Les prérequis académiques essentiels sont présents.')
    expect(host.querySelector('a[href="/app/classes"]')?.textContent).toBe('Gérer les classes')
    expect(host.querySelector('a[href="#academic-structure"]')?.textContent).toBe('Configurer la structure')
    expect((host.querySelector('.academic-setup__structure-create input') as HTMLInputElement).value).toBe('Structure scolaire RDC')
    expect((host.querySelector('.academic-setup__disclosure') as HTMLDetailsElement).open).toBe(false)
    expect(listAcademicPolicies).not.toHaveBeenCalled()
  })

  it('loads custom grading policies only when the optional section is opened', async () => {
    renderPage()
    await settle()
    expect(listAcademicPolicies).not.toHaveBeenCalled()

    const disclosure = host.querySelector('.academic-setup__disclosure') as HTMLDetailsElement
    await act(async () => {
      disclosure.querySelector('summary')?.click()
      await Promise.resolve()
    })
    await settle()

    expect(listAcademicPolicies).toHaveBeenCalledOnce()
    expect(disclosure.open).toBe(true)
    expect(host.textContent).toContain('Créer une version de politique')
  })

  it('does not mark periods complete when they belong to another academic year or calendar', async () => {
    mockPeriods.mockResolvedValue([{
      id: 'period-2', name: 'Période hors configuration', start_date: '2026-09-01',
      end_date: '2026-12-20', academic_year_id: 'other-year',
      academic_calendar_id: 'calendar-1',
    }])
    renderPage()
    await settle()

    expect(host.textContent).toContain('Configuration à compléter')
    const periodStep = [...host.querySelectorAll('.academic-setup__step')]
      .find((step) => step.textContent?.includes('Périodes de l’année active'))
    expect(periodStep?.textContent).toContain('À faire')
    expect(host.querySelector('[role="progressbar"]')?.getAttribute('aria-valuenow')).toBe('83')
  })

  it('keeps setup incomplete until the school activates its own structure', async () => {
    mockStructures.mockResolvedValue([])
    renderPage()
    await settle()

    const structureStep = [...host.querySelectorAll('.academic-setup__step')]
      .find((step) => step.textContent?.includes('Structure scolaire'))
    expect(structureStep?.textContent).toContain('À faire')
    expect(host.querySelector('[role="progressbar"]')?.getAttribute('aria-valuenow')).toBe('83')
  })

  it('lets an administrator select a draft and open a node for editing', async () => {
    mockStructures.mockResolvedValue([{
      id: 'draft-1', tenant_id: 'tenant-1', name: 'Structure personnalisée',
      version: 1, status: 'DRAFT', template_key: null, template_version: null,
      created_at: '2026-01-01T00:00:00', updated_at: '2026-01-01T00:00:00',
      nodes: [{
        id: 'cycle-1', tenant_id: 'tenant-1', profile_id: 'draft-1',
        parent_node_id: null, node_type: 'CYCLE', code: 'CYCLE_A',
        name: 'Cycle A', sort_order: 1, duration_years: 2,
        official_reference: null, reference_status: 'CUSTOM', metadata: {},
      }],
    }])
    renderPage()
    await settle()

    const customize = [...host.querySelectorAll('button')]
      .find((button) => button.textContent === 'Personnaliser') as HTMLButtonElement
    await act(async () => { customize.click(); await Promise.resolve() })
    const edit = [...host.querySelectorAll('button')]
      .find((button) => button.textContent?.trim() === 'Modifier') as HTMLButtonElement
    await act(async () => { edit.click(); await Promise.resolve() })

    expect(host.textContent).toContain('Modifier un élément')
    expect(host.textContent).toContain('Enregistrer les modifications')
    expect(host.querySelector('input[placeholder="Ex. CYCLE_A"]')?.getAttribute('value')).toBe('CYCLE_A')
    expect(mockUpdateStructureNode).not.toHaveBeenCalled()
    expect(mockDeleteStructureNode).not.toHaveBeenCalled()
  })

  it('offers a retry after an API failure', async () => {
    mockPeriods.mockRejectedValueOnce(new Error('network'))
    renderPage()
    await settle()

    expect(host.querySelector('[role="alert"]')?.textContent).toContain('ne peut pas être chargée')
    mockPeriods.mockResolvedValue([{
      id: 'period-1', name: 'Trimestre 1', start_date: '2026-09-01',
      end_date: '2026-12-20', academic_year_id: 'year-1',
      academic_calendar_id: 'calendar-1',
    }])
    const retry = host.querySelector('[role="alert"] button') as HTMLButtonElement
    await act(async () => {
      retry.click()
      await Promise.resolve()
      await Promise.resolve()
    })
    await settle()

    expect(mockPeriods).toHaveBeenCalledTimes(2)
    expect(host.querySelector('[role="alert"]')).toBeNull()
    expect(host.textContent).toContain('Configuration académique prête')
  })
})
