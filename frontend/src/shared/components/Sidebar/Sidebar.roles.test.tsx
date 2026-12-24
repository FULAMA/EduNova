// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import { Sidebar } from './Sidebar'

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

let root: Root | undefined
let host: HTMLDivElement | undefined

function hrefsFor(role: string): string[] {
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
  act(() => {
    root?.render(createElement(MemoryRouter, null, createElement(Sidebar, { role })))
  })
  return [...host.querySelectorAll<HTMLAnchorElement>('nav a')].map(
    (link) => link.getAttribute('href') ?? '',
  )
}

afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  root = undefined
  host = undefined
})

describe('Sidebar by role', () => {
  it('shows every module to ADMIN', () => {
    expect(hrefsFor('ADMIN')).toHaveLength(23)
  })

  it('exposes the Intelligence workspace to every authenticated portal role', () => {
    for (const role of ['ADMIN', 'DIRECTION', 'PROF', 'TEACHER', 'ACCOUNTANT', 'CASHIER', 'PARENT', 'STUDENT']) {
      expect(hrefsFor(role)).toContain('/app/intelligence')
    }
  })

  it('shows the student portal directly instead of an ambiguous dashboard link', () => {
    expect(hrefsFor('STUDENT')).toEqual(['/app/student-portal', '/app/intelligence'])
  })

  it('shows the parent area and Intelligence to PARENT', () => {
    expect(hrefsFor('PARENT')).toEqual(['/app/parent-portal', '/app/intelligence'])
  })

  it('shows only the teacher work areas and Intelligence to teacher roles', () => {
    const expected = ['/app/teacher-portal', '/app/pedagogy-support', '/app/timetable', '/app/my-work', '/app/intelligence', '/app/my-hr']
    expect(hrefsFor('PROF')).toEqual(expected)
    expect(hrefsFor('TEACHER')).toEqual(expected)
  })

  it('keeps accountant navigation focused on daily finance tasks', () => {
    expect(hrefsFor('ACCOUNTANT')).toEqual(['/app', '/app/finance', '/app/my-work', '/app/intelligence', '/app/my-hr'])
  })

  it('shows dashboard, finance and Intelligence to a cashier', () => {
    expect(hrefsFor('CASHIER')).toEqual(['/app', '/app/finance', '/app/my-work', '/app/intelligence', '/app/my-hr'])
  })

  it('shows dashboard, administration and Intelligence to direction', () => {
    expect(hrefsFor('DIRECTION')).toEqual(['/app', '/app/students', '/app/enrollments', '/app/attendance', '/app/finance', '/app/intelligence', '/app/classes', '/app/academic-results', '/app/timetable', '/app/document-requests', '/app/announcements', '/app/secretariat', '/app/my-work', '/app/staff', '/app/hr', '/app/my-hr', '/app/permissions', '/app/pedagogy-support', '/app/copilot', '/app/branding', '/app/custom-modules'])
  })
})
