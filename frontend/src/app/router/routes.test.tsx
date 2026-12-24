// @vitest-environment jsdom
import { act, createElement, isValidElement, type ReactNode } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { createMemoryRouter, MemoryRouter, RouterProvider } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { routes } from './routes'
import { RequireAuth } from '../../features/auth/components/RequireAuth'
import { Sidebar } from '../../shared/components/Sidebar/Sidebar'

vi.mock('../../features/auth/components/RequireAuth', () => ({
  RequireAuth: ({ children }: { children: ReactNode }) => children,
}))

vi.mock('../../shared/components/Topbar/Topbar', () => ({
  Topbar: () => null,
}))

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

let root: Root | undefined
let host: HTMLDivElement

function renderAt(path: string) {
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  act(() => {
    root?.render(createElement(RouterProvider, { router }))
  })
  return host
}

function loadRouteModule(route: (typeof routes)[number] | undefined) {
  if (typeof route?.lazy !== 'function') {
    throw new Error('Route lazy absente.')
  }
  return route.lazy()
}

afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  root = undefined
})

describe('frontend routes', () => {
  it('shows a fallback for unknown URLs', () => {
    const page = renderAt('/unknown-page')

    expect(page.textContent).toContain('Page introuvable')
    expect(page.querySelector('a[href="/app"]')?.textContent).toContain('Retour au tableau de bord')
  })

  it('shows a fallback for unknown paths inside the protected app shell', () => {
    const page = renderAt('/app/unknown-page')

    expect(page.textContent).toContain('Page introuvable')
  })

  it('keeps login and protected app route declarations', () => {
    const loginRoute = routes.find((route) => route.path === '/login')
    const appRoute = routes.find((route) => route.path === '/app')

    expect(loginRoute).toBeDefined()
    expect(appRoute && isValidElement(appRoute.element) && appRoute.element.type).toBe(RequireAuth)
  })

  it('lazy loads authentication and feature page modules', () => {
    const loginRoute = routes.find((route) => route.path === '/login')
    const appRoute = routes.find((route) => route.path === '/app')
    const lazyFeaturePaths = [
      'students',
      'students/:studentId',
      'academic-catalogues',
      'academic-results',
      'classes',
      'enrollments',
      'attendance',
      'finance',
      'intelligence',
      'document-requests',
      'announcements',
      'staff',
      'parent-portal',
      'student-portal',
      'teacher-portal',
      'timetable',
    ]

    expect(loginRoute?.lazy).toBeTypeOf('function')
    for (const path of lazyFeaturePaths) {
      expect(appRoute?.children?.find((route) => route.path === path)?.lazy).toBeTypeOf('function')
    }
  })

  it('provides an accessible fallback while lazy routes load', async () => {
    const loginRoute = routes.find((route) => route.path === '/login')
    const appRoute = routes.find((route) => route.path === '/app')
    const studentRoute = appRoute?.children?.find((route) => route.path === 'students')

    await expect(loadRouteModule(loginRoute)).resolves.toHaveProperty('HydrateFallback')
    await expect(loadRouteModule(studentRoute)).resolves.toHaveProperty('HydrateFallback')
  })

  it('loads the login page without a React Router hydration fallback warning', async () => {
    const warning = vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    try {
      const page = renderAt('/login')
      await act(() => new Promise<void>((resolve) => window.setTimeout(resolve, 25)))

      expect(page.querySelector('main.login-page')).not.toBeNull()
      expect(warning.mock.calls.flat().join(' ')).not.toContain('No HydrateFallback element provided')
    } finally {
      warning.mockRestore()
    }
  })

  it('only displays sidebar links that resolve to declared app routes', () => {
    host = document.createElement('div')
    document.body.append(host)
    root = createRoot(host)
    act(() => {
      root?.render(createElement(
        MemoryRouter,
        null,
        createElement(Sidebar),
      ))
    })

    const appRoute = routes.find((route) => route.path === '/app')
    const registeredPaths = new Set([
      '/app',
      ...(appRoute?.children ?? [])
        .filter((route) => route.path && route.path !== '*')
        .map((route) => `/app/${route.path}`),
    ])
    const sidebarLinks = [...host.querySelectorAll<HTMLAnchorElement>('nav a, .sidebar__footer a')]

    expect(sidebarLinks.length).toBeGreaterThan(0)
    expect(sidebarLinks.every((link) => registeredPaths.has(link.getAttribute('href') ?? ''))).toBe(true)
    expect(host.textContent).not.toContain('Enseignants')
    expect(host.textContent).not.toContain('Évaluations')
    expect(host.textContent).not.toContain('Bulletins')
    expect(host.textContent).not.toContain('Paramètres')
  })
})
