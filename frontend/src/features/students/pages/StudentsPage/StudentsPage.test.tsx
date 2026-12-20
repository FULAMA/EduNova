// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../../../../shared/api/client'
import { commitStudentImport, createStudent, listStudents, previewStudentImport } from '../../services/student.service'
import StudentsPage from './StudentsPage'
import { MemoryRouter } from 'react-router-dom'
import { createRoot, type Root } from 'react-dom/client'
import { act, createElement } from 'react'
import type { AuthenticatedUser } from '../../../auth/services/auth.service'
import { CurrentUserContext } from '../../../auth/components/current-user.context'

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

vi.mock('../../services/student.service', () => ({ createStudent: vi.fn(), listStudents: vi.fn(), previewStudentImport: vi.fn(), commitStudentImport: vi.fn() }))
const mockedListStudents = vi.mocked(listStudents)
const mockedCreateStudent = vi.mocked(createStudent)
const mockedPreviewImport = vi.mocked(previewStudentImport)
const mockedCommitImport = vi.mocked(commitStudentImport)
let root: Root
let host: HTMLDivElement

const adminUser: AuthenticatedUser = {
  id: 'u1', email: 'admin@example.test', role: 'ADMIN', is_active: true, two_factor_enabled: false,
}

function renderPage() {
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
  act(() => root.render(
    createElement(MemoryRouter, null,
      createElement(CurrentUserContext.Provider, { value: adminUser },
        createElement(StudentsPage)
      )
    )
  ))
  return host
}

async function settle() {
  await act(async () => { await Promise.resolve(); await Promise.resolve() })
}

describe('StudentsPage', () => {
  afterEach(() => {
    act(() => root?.unmount())
    host?.remove()
    vi.resetAllMocks()
  })

  it('shows loading then API data and filters by name', async () => {
    let resolveRequest: ((students: Awaited<ReturnType<typeof listStudents>>) => void) | undefined
    mockedListStudents.mockReturnValue(new Promise((resolve) => { resolveRequest = resolve }))
    const page = renderPage()
    expect(page.textContent).toContain('Chargement des élèves...')
    await act(async () => {
      resolveRequest?.([{ id: '1', firstName: 'Ada', lastName: 'Lovelace', email: null, status: 'active' }])
    })
    expect(page.textContent).toContain('Ada Lovelace')
    const search = page.querySelector('input[type="search"]')!
    act(() => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set?.call(search, 'Grace')
      search.dispatchEvent(new Event('input', { bubbles: true }))
    })
    expect(page.textContent).toContain('Aucun élève trouvé')
  })

  it('previews CSV import and requires duplicate confirmation before committing', async () => {
    mockedListStudents.mockResolvedValue([])
    mockedPreviewImport.mockResolvedValue({
      preview_id: 'preview-1',
      total_lines: 2,
      valid_count: 1,
      error_count: 1,
      valid_rows: [{
        line: 2,
        values: { first_name: 'Aline', last_name: 'Mbuyi', email: null, phone: null, registration_number: 'EDU-002' },
        potential_duplicates: [{ id: 'existing', first_name: 'Aline', last_name: 'Mbuyi', registration_number: null }],
      }],
      errors: [{ line: 3, first_name: '', last_name: 'Kabila', errors: ['Le prénom est obligatoire.'] }],
    })
    mockedCommitImport.mockResolvedValue({
      created_count: 1, failed_count: 0,
      created: [{ line: 2, student_id: 'created', first_name: 'Aline', last_name: 'Mbuyi', registration_number: 'EDU-002' }],
      failed: [],
    })
    const page = renderPage()
    await settle()
    const file = new File(['first_name,last_name\nAline,Mbuyi'], 'eleves.csv', { type: 'text/csv' })
    Object.defineProperty(file, 'text', { value: vi.fn().mockResolvedValue('first_name,last_name\nAline,Mbuyi') })
    const fileInput = page.querySelector('input[type="file"]') as HTMLInputElement
    Object.defineProperty(fileInput, 'files', { value: [file] })
    await act(async () => {
      fileInput.dispatchEvent(new Event('change', { bubbles: true }))
      await Promise.resolve()
      await Promise.resolve()
    })

    expect(mockedPreviewImport).toHaveBeenCalledWith('first_name,last_name\nAline,Mbuyi')
    expect(page.textContent).toContain('1 valide(s), 1 en erreur')
    expect(page.textContent).toContain('doublons potentiels')
    const importButton = [...page.querySelectorAll('button')].find((item) => item.textContent?.includes('Importer 1 élève'))
    expect(importButton?.disabled).toBe(true)

    const confirmation = page.querySelector('input[type="checkbox"]') as HTMLInputElement
    act(() => confirmation.click())
    const enabledImportButton = [...page.querySelectorAll('button')].find((item) => item.textContent?.includes('Importer 1 élève'))
    expect(enabledImportButton?.disabled).toBe(false)
    await act(async () => enabledImportButton?.click())
    await settle()
    expect(mockedCommitImport).toHaveBeenCalledWith('preview-1')
    expect(page.textContent).toContain('Import terminé : 1 créé(s), 0 en échec')
  })

  it('shows genuine empty state', async () => {
    mockedListStudents.mockResolvedValue([])
    const page = renderPage()
    await settle()
    expect(page.textContent).toContain('Cet établissement ne possède encore aucun élève.')
  })

  it('keeps the student form focused on essentials while preserving optional family details', async () => {
    mockedListStudents.mockResolvedValue([])
    const page = renderPage()
    await settle()

    act(() => page.querySelector('.students-page__create-panel summary')?.dispatchEvent(new MouseEvent('click', { bubbles: true })))
    const groups = [...page.querySelectorAll('.student-personal-fields')] as HTMLDetailsElement[]
    expect(groups.map((group) => [group.querySelector('summary span')?.textContent, group.open])).toEqual([
      ['Identité et coordonnées', true],
      ['Famille et tuteur', false],
      ['Suivi familial facultatif', false],
    ])
    expect(page.textContent).toContain('Nom du père')

    act(() => groups[1].querySelector('summary')?.dispatchEvent(new MouseEvent('click', { bubbles: true })))
    expect(groups[1].open).toBe(true)
    expect(page.querySelector('#create-student-father_name')).not.toBeNull()
    expect(page.textContent).toContain('Responsables légaux et contacts')
  })

  it('shows a non-blocking duplicate warning after creating a same-name student', async () => {
    mockedListStudents.mockResolvedValue([])
    mockedCreateStudent.mockResolvedValue({
      id: 'new-id', firstName: 'Ada', lastName: 'Lovelace', email: null, status: 'active',
      potentialDuplicates: [{ id: 'existing-id', firstName: 'Ada', lastName: 'Lovelace' }],
    })
    const page = renderPage()
    await settle()

    const inputs = page.querySelectorAll('form input')
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set
    act(() => {
      setter?.call(inputs[0], 'Ada')
      inputs[0].dispatchEvent(new Event('input', { bubbles: true }))
      setter?.call(inputs[1], 'Lovelace')
      inputs[1].dispatchEvent(new Event('input', { bubbles: true }))
    })
    await act(async () => {
      page.querySelector('form')?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
      await Promise.resolve()
      await Promise.resolve()
    })

    expect(page.textContent).toContain('Vérifiez manuellement les dossiers')
    expect(page.textContent).toContain('aucune fusion')
  })

  it.each([
    [401, 'Votre session a expiré. Veuillez vous reconnecter.'],
    [403, 'Votre compte ne peut pas consulter les élèves de cet établissement.'],
    [0, 'Impossible de charger les élèves pour le moment.'],
  ])('shows safe error text for status %i', async (status, message) => {
    mockedListStudents.mockRejectedValue(new ApiError(status, 'internal'))
    const page = renderPage()
    await settle()
    expect(page.textContent).toContain(message)
    expect(page.querySelector('[role="alert"]')).not.toBeNull()
  })

  it('retries a failed API request', async () => {
    mockedListStudents.mockRejectedValueOnce(new ApiError(0, 'internal'))
      .mockResolvedValueOnce([{ id: '1', firstName: 'Ada', lastName: 'Lovelace', email: null, status: 'active' }])
    const page = renderPage()
    await settle()
    const retryButton = page.querySelector('[role="alert"] button')!
    act(() => retryButton.dispatchEvent(new MouseEvent('click', { bubbles: true })))
    await settle()
    expect(page.textContent).toContain('Ada Lovelace')
  })
})
