// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'
import { QuickActions } from './QuickActions'

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true
let root: Root | undefined
let host: HTMLDivElement

afterEach(() => { act(() => root?.unmount()); host?.remove(); root = undefined })

function renderQuickActions(role: string | undefined) {
  host = document.createElement('div'); document.body.append(host); root = createRoot(host)
  act(() => root?.render(
    createElement(MemoryRouter, null, createElement(QuickActions, { role })),
  ))
}

describe('QuickActions', () => {
  it('shows daily modules an admin can access', () => {
    renderQuickActions('ADMIN')
    const labels = [...host.querySelectorAll('.quick-actions__label')].map((el) => el.textContent)
    expect(labels).toContain('Gérer les élèves')
    expect(labels).toContain('Traiter les inscriptions')
    expect(labels).toContain('Gérer les finances')
  })

  it('hides modules the role cannot access to avoid 403 dead ends', () => {
    renderQuickActions('ACCOUNTANT')
    const labels = [...host.querySelectorAll('.quick-actions__label')].map((el) => el.textContent)
    expect(labels).toContain('Gérer les finances')
    expect(labels).not.toContain('Gérer les élèves')
    expect(labels).not.toContain('Traiter les inscriptions')
  })

  it('renders nothing when no module is accessible', () => {
    renderQuickActions('STUDENT')
    expect(host.querySelector('.quick-actions')).toBeNull()
  })

  it('keeps navigation keyboard accessible with descriptive links', () => {
    renderQuickActions('DIRECTION')
    const links = [...host.querySelectorAll('.quick-actions__item')] as HTMLAnchorElement[]
    expect(links.length).toBeGreaterThan(0)
    for (const link of links) {
      expect(link.getAttribute('href')).toMatch(/^\/app\//)
    }
  })
})
