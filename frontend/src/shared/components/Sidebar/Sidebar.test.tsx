// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { Sidebar } from './Sidebar'

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

let root: Root | undefined
let host: HTMLDivElement

function renderSidebar(
  initialEntries = ['/app'],
  props: { isMobileOpen?: boolean; onClose?: () => void; role?: string } = {},
) {
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
  act(() =>
    root?.render(
      createElement(MemoryRouter, { initialEntries }, createElement(Sidebar, props)),
    ),
  )
  return host
}

describe('Sidebar', () => {
  afterEach(() => {
    act(() => root?.unmount())
    host?.remove()
    document.getElementById('topbar-menu-button')?.remove()
  })

  it('keeps every navigation link named and labeled in compact viewport layouts', () => {
    const page = renderSidebar()
    const links = Array.from(page.querySelectorAll('nav a'))

    expect(links).toHaveLength(24)
    expect(links.map((link) => link.getAttribute('aria-label'))).toEqual([
      'Tableau de bord',
      'Élèves',
      'Classes',
      'Inscriptions',
      'Emploi du temps',
      'Présences',
      'Suivi pédagogique',
      'Finances',
      'Secrétariat',
      'Suivi secrétariat',
      'Mes tâches',
      'Personnel',
      'Gestion RH',
      'Mes congés',
      'Habilitations',
      'Copilote IA',
      'Assistant EduNova',
      'Personnalisation',
      'Mise en service',
      'Configuration scolaire',
      'Modules personnalisés',
      'Espace élève',
      'Espace parent',
      'Espace enseignant',
    ])
    expect(links.every((link) => link.textContent?.includes(link.getAttribute('aria-label') ?? ''))).toBe(true)
    expect(links.map((link) => link.getAttribute('href'))).toEqual([
      '/app',
      '/app/students',
      '/app/classes',
      '/app/enrollments',
      '/app/timetable',
      '/app/attendance',
      '/app/pedagogy-support',
      '/app/finance',
      '/app/document-requests',
      '/app/secretariat',
      '/app/my-work',
      '/app/staff',
      '/app/hr',
      '/app/my-hr',
      '/app/permissions',
      '/app/copilot',
      '/app/intelligence',
      '/app/branding',
      '/app/setup',
      '/app/academic-catalogues',
      '/app/custom-modules',
      '/app/student-portal',
      '/app/parent-portal',
      '/app/teacher-portal',
    ])
  })

  it('filters navigation without accents and restores it when cleared', () => {
    const page = renderSidebar()
    const input = page.querySelector<HTMLInputElement>('#sidebar-search')!
    const setValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!
    act(() => {
      setValue.call(input, 'eleves')
      input.dispatchEvent(new Event('input', { bubbles: true }))
    })
    expect(Array.from(page.querySelectorAll('nav a')).map((link) => link.textContent)).toEqual(['Élèves'])
    expect(page.querySelector('nav details')?.hasAttribute('open')).toBe(true)
    act(() => page.querySelector<HTMLButtonElement>('[aria-label="Effacer la recherche"]')?.click())
    expect(page.querySelectorAll('nav a')).toHaveLength(24)
  })
  it('groups navigation and opens the current section automatically', () => {
    const page = renderSidebar(['/app/hr'], { role: 'ADMIN' })
    const currentGroup = Array.from(page.querySelectorAll('nav details')).find((group) =>
      group.querySelector('a[aria-current="page"]'),
    )

    expect(currentGroup?.querySelector('summary')?.textContent).toContain('Administration')
    expect(currentGroup?.hasAttribute('open')).toBe(true)
    expect(page.querySelectorAll('nav details')).toHaveLength(7)
  })

  it('shows only the work areas available to the signed-in role', () => {
    const page = renderSidebar(['/app/teacher-portal'], { role: 'PROF' })
    const labels = Array.from(page.querySelectorAll('nav a')).map((link) => link.textContent?.trim())

    expect(labels).toEqual(['Suivi pédagogique', 'Mes tâches', 'Mes congés', 'Assistant EduNova', 'Espace enseignant', 'Emploi du temps'])
    expect(page.querySelector('a[href="/app/hr"]')).toBeNull()
    expect(page.querySelector('a[href="/app/finance"]')).toBeNull()
  })

  it('exposes the active navigation page to assistive technology', () => {
    const page = renderSidebar(['/app/classes'])
    const activeLink = page.querySelector('nav a[aria-current="page"]')

    expect(activeLink?.getAttribute('href')).toBe('/app/classes')
    expect(activeLink?.textContent).toContain('Classes')
  })

  it('closes on Escape and restores focus to the menu trigger', () => {
    const onClose = vi.fn()
    const trigger = document.createElement('button')
    trigger.id = 'topbar-menu-button'
    document.body.append(trigger)

    renderSidebar(['/app'], { isMobileOpen: true, onClose })

    expect(document.activeElement?.className).toBe('sidebar__close')

    act(() => {
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    })

    expect(onClose).toHaveBeenCalledOnce()
    expect(document.activeElement).toBe(trigger)
  })
  it('keeps keyboard focus inside the open mobile navigation', () => {
    const trigger = document.createElement('button')
    trigger.id = 'topbar-menu-button'
    document.body.append(trigger)

    const page = renderSidebar(['/app'], { isMobileOpen: true, onClose: vi.fn() })
    const closeButton = page.querySelector<HTMLButtonElement>('.sidebar__close')
    const lastGroupSummary = Array.from(page.querySelectorAll<HTMLElement>('nav summary')).at(-1)

    expect(document.activeElement).toBe(closeButton)

    act(() => {
      closeButton?.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, bubbles: true }))
    })
    expect(document.activeElement).toBe(lastGroupSummary)

    act(() => {
      lastGroupSummary?.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', bubbles: true }))
    })
    expect(document.activeElement).toBe(closeButton)
  })

})
