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
  props: { isMobileOpen?: boolean; onClose?: () => void } = {},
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

    expect(links).toHaveLength(10)
    expect(links.map((link) => link.getAttribute('aria-label'))).toEqual([
      'Tableau de bord',
      'Élèves',
      'Classes',
      'Inscriptions',
      'Présences',
      'Finances',
      'Configuration scolaire',
      'Espace parent',
      'Espace enseignant',
      'Emploi du temps',
    ])
    expect(links.every((link) => link.textContent?.includes(link.getAttribute('aria-label') ?? ''))).toBe(true)
    expect(links.map((link) => link.getAttribute('href'))).toEqual([
      '/app',
      '/app/students',
      '/app/classes',
      '/app/enrollments',
      '/app/attendance',
      '/app/finance',
      '/app/academic-catalogues',
      '/app/parent-portal',
      '/app/teacher-portal',
      '/app/timetable',
    ])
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
    const links = Array.from(page.querySelectorAll<HTMLAnchorElement>('nav a'))
    const lastLink = links[links.length - 1]

    expect(document.activeElement).toBe(closeButton)

    act(() => {
      closeButton?.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, bubbles: true }))
    })
    expect(document.activeElement).toBe(lastLink)

    act(() => {
      lastLink?.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', bubbles: true }))
    })
    expect(document.activeElement).toBe(closeButton)
  })

})
