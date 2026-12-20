// @vitest-environment jsdom
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { normalizeStudentSearch, studentStatusLabel } from '../../student-presentation'
import { personalDetailsDraft } from '../../types/student-personal-details'
import { StudentTable } from './StudentTable'

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true
let root: Root | undefined
let host: HTMLDivElement

afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  root = undefined
})

describe('Présentation des dossiers élèves', () => {
  it('normalise les accents et la casse pour la recherche', () => {
    expect(normalizeStudentSearch('  ÉLÈVE  ')).toBe('eleve')
    expect(normalizeStudentSearch('Kabéya')).toBe('kabeya')
  })

  it('affiche le matricule, le postnom et le statut du dossier', () => {
    host = document.createElement('div')
    document.body.append(host)
    root = createRoot(host)
    act(() => root?.render(
      <MemoryRouter><StudentTable students={[
        { id: 'dossier-1', firstName: 'Marie', lastName: 'Kabeya', studentNumber: 'MAT-001',
          status: 'active', personalDetails: { ...personalDetailsDraft(), post_name: 'Mbuyi' } },
        { id: 'dossier-2', firstName: 'Paul', lastName: 'Diallo', status: 'suspended' },
      ]} /></MemoryRouter>,
    ))
    expect(host.textContent).toContain('MAT-001')
    expect(host.textContent).toContain('Mbuyi')
    expect(host.textContent).toContain('Non renseigné')
    expect(host.textContent).toContain('Actif')
    expect(host.textContent).toContain('Suspendu')
    expect([...host.querySelectorAll('th')].map((heading) => heading.textContent)).not.toContain('Identifiant du dossier')
    expect(host.textContent).not.toContain('dossier-1')
    expect(host.querySelector('a')?.getAttribute('href')).toBe('/app/students/dossier-1')
  })

  it('nomme chaque statut administratif', () => {
    expect(['active', 'inactive', 'suspended', 'graduated', 'withdrawn'].map(
      (status) => studentStatusLabel(status as Parameters<typeof studentStatusLabel>[0]),
    )).toEqual(['Actif', 'Inactif', 'Suspendu', 'Diplômé', 'Retiré'])
  })
})
