import type { ComponentType, ReactNode } from 'react'
import { Navigate, type RouteObject } from 'react-router-dom'

import { RequireAuth } from '../../features/auth/components/RequireAuth'
import { RequireRole } from '../../features/auth/components/RequireRole'
import type { AppModule } from '../../features/auth/permissions'
import { AppShell } from '../../shared/components/AppShell/AppShell'
import { NotFoundPage } from '../../shared/components/NotFoundPage/NotFoundPage'
import { HomePage } from './HomePage'

type DefaultPageModule = { default: ComponentType }

function guarded(module: AppModule, element: ReactNode): ReactNode {
  return <RequireRole module={module}>{element}</RequireRole>
}

function lazyPage(loader: () => Promise<DefaultPageModule>) {
  return async () => {
    const { default: Page } = await loader()
    return { Component: Page }
  }
}

function lazyGuardedPage(module: AppModule, loader: () => Promise<DefaultPageModule>) {
  return async () => {
    const { default: Page } = await loader()
    return { Component: () => guarded(module, <Page />) }
  }
}

// Preview routes are excluded from production builds.
const previewRoutes: RouteObject[] = import.meta.env.DEV
  ? [
      {
        path: '/preview',
        lazy: async () => {
          const { PreviewLayout } = await import('../../features/preview/components/PreviewLayout')
          return { Component: PreviewLayout }
        },
        children: [
          {
            index: true,
            lazy: async () => {
              const { PreviewDashboard } = await import('../../features/preview/pages/PreviewDashboard')
              return { Component: PreviewDashboard }
            },
          },
        ],
      },
    ]
  : []

export const routes: RouteObject[] = [
  ...previewRoutes,
  { path: '/', element: <Navigate to="/app" replace /> },
  {
    path: '/login',
    lazy: lazyPage(() => import('../../features/auth/pages/LoginPage')),
  },
  {
    path: '/register',
    lazy: lazyPage(() => import('../../features/auth/pages/RegisterEstablishmentPage')),
  },
  { path: '/register-establishment', element: <Navigate to="/register" replace /> },
  {
    path: '/login/select-tenant',
    lazy: lazyPage(() => import('../../features/auth/pages/TenantSelectionPage')),
  },
  {
    path: '/login/2fa',
    lazy: lazyPage(() => import('../../features/auth/pages/TwoFactorPage')),
  },
  {
    path: '/app',
    element: (
      <RequireAuth>
        <AppShell />
      </RequireAuth>
    ),
    children: [
      { index: true, element: <HomePage /> },
      {
        path: 'students',
        lazy: lazyGuardedPage('students', () => import('../../features/students/pages/StudentsPage/StudentsPage')),
      },
      {
        path: 'students/:studentId',
        lazy: lazyGuardedPage('students', () => import('../../features/students/pages/StudentDetailPage/StudentDetailPage')),
      },
      {
        path: 'academic-catalogues',
        lazy: lazyGuardedPage('academic-catalogues', () => import('../../features/academic-catalogues/AcademicCataloguesPage')),
      },
      {
        path: 'classes',
        lazy: lazyGuardedPage('classes', () => import('../../features/classes/ClassesPage')),
      },
      {
        path: 'enrollments',
        lazy: lazyGuardedPage('enrollments', () => import('../../features/enrollments/EnrollmentsPage')),
      },
      {
        path: 'attendance',
        lazy: lazyGuardedPage('attendance', () => import('../../features/attendance/AttendancePage')),
      },
      {
        path: 'finance',
        lazy: lazyGuardedPage('finance', () => import('../../features/finance/FinancePage')),
      },
      {
        path: 'parent-portal',
        lazy: lazyGuardedPage('parent-portal', () => import('../../features/parents/ParentPortalPage')),
      },
      {
        path: 'student-portal',
        lazy: lazyGuardedPage('student-portal', () => import('../../features/students/pages/StudentPortalPage/StudentPortalPage')),
      },
      {
        path: 'teacher-portal',
        lazy: lazyGuardedPage('teacher-portal', () => import('../../features/teachers/TeacherPortalPage')),
      },
      {
        path: 'timetable',
        lazy: lazyGuardedPage('timetable', () => import('../../features/timetable/TimetablePage')),
      },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
  { path: '*', element: <NotFoundPage /> },
]
