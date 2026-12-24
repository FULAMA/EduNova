import type { ComponentType, ReactNode } from 'react'
import { Navigate, type RouteObject } from 'react-router-dom'

import { RequireAuth } from '../../features/auth/components/RequireAuth'
import { RequireRole } from '../../features/auth/components/RequireRole'
import type { AppModule } from '../../features/auth/permissions'
import { AppShell } from '../../shared/components/AppShell/AppShell'
import { NotFoundPage } from '../../shared/components/NotFoundPage/NotFoundPage'
import { HomePage } from './HomePage'

type DefaultPageModule = { default: ComponentType }

function RouteLoading() {
  return <div role="status" aria-live="polite">Chargement de la page…</div>
}

function guarded(module: AppModule, element: ReactNode): ReactNode {
  return <RequireRole module={module}>{element}</RequireRole>
}

function lazyPage(loader: () => Promise<DefaultPageModule>) {
  return async () => {
    const { default: Page } = await loader()
    return { Component: Page, HydrateFallback: RouteLoading }
  }
}

function lazyGuardedPage(module: AppModule, loader: () => Promise<DefaultPageModule>) {
  return async () => {
    const { default: Page } = await loader()
    return { Component: () => guarded(module, <Page />), HydrateFallback: RouteLoading }
  }
}

// Preview routes are excluded from production builds.
const previewRoutes: RouteObject[] = import.meta.env.DEV
  ? [
      {
        path: '/preview',
        lazy: async () => {
          const { PreviewLayout } = await import('../../features/preview/components/PreviewLayout')
          return { Component: PreviewLayout, HydrateFallback: RouteLoading }
        },
        children: [
          {
            index: true,
            lazy: async () => {
              const { PreviewDashboard } = await import('../../features/preview/pages/PreviewDashboard')
              return { Component: PreviewDashboard, HydrateFallback: RouteLoading }
            },
          },
          {
            path: 'portails/:role',
            lazy: async () => {
              const { PreviewRolePortals } = await import('../../features/preview/pages/PreviewRolePortals')
              return { Component: PreviewRolePortals, HydrateFallback: RouteLoading }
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
  },  {
    path: '/platform-control',
    lazy: async () => {
      const { default: Page } = await import('../../features/platform-control/PlatformControlPage')
      return { Component: () => <RequireAuth><Page /></RequireAuth>, HydrateFallback: RouteLoading }
    },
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
    path: '/activate-student',
    lazy: async () => {
      const { default: Page } = await import('../../features/students/pages/ActivateStudentPage')
      return { Component: Page, HydrateFallback: RouteLoading }
    },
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
      { path: 'guide', lazy: lazyPage(() => import('../../features/guide/GuidePage')) },
      {
        path: 'students',
        lazy: lazyGuardedPage('students', () => import('../../features/students/pages/StudentsPage/StudentsPage')),
      },
      {
        path: 'students/:studentId',
        lazy: lazyGuardedPage('students', () => import('../../features/students/pages/StudentDetailPage/StudentDetailPage')),
      },
      {
        path: 'branding',
        lazy: lazyGuardedPage('school-branding', () => import('../../features/setup/SchoolBrandingPage')),
      },
      {
        path: 'setup',
        lazy: lazyGuardedPage('academic-catalogues', () => import('../../features/setup/AcademicSetupPage')),
      },
      {
        path: 'academic-catalogues',
        lazy: lazyGuardedPage('academic-catalogues', () => import('../../features/academic-catalogues/AcademicCataloguesPage')),
      },
      {
        path: 'academic-results',
        lazy: lazyGuardedPage('academic-results', () => import('../../features/teachers/AssessmentReviewPage')),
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
        path: 'admissions',
        lazy: lazyGuardedPage('admissions', () => import('../../features/admissions/AdmissionsPage')),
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
        path: 'finance-intelligence',
        lazy: lazyGuardedPage('finance-intelligence', () => import('../../features/admin/FinancialIntelligencePage')),
      },
      {
        path: 'document-requests',
        lazy: lazyGuardedPage('document-requests', () => import('../../features/admin/DocumentRequestInboxPage')),
      },
      {
        path: 'announcements',
        lazy: lazyGuardedPage('communications', () => import('../../features/communications/CommunicationsPage')),
      },
      {
        path: 'secretariat',
        lazy: lazyGuardedPage('document-requests', () => import('../../features/admin/SecretariatWorkflowPage')),
      },
      {
        path: 'my-work',
        lazy: lazyGuardedPage('secretariat-my-work', () => import('../../features/admin/MySecretariatWorkPage')),
      },
      {
        path: 'pedagogy-support',
        lazy: lazyGuardedPage('pedagogy-support', () => import('../../features/students/TeacherSupportPage')),
      },
      {
        path: 'staff',
        lazy: lazyGuardedPage('staff', () => import('../../features/admin/StaffDirectoryPage')),
      },
      {
        path: 'hr',
        lazy: lazyGuardedPage('hr', () => import('../../features/admin/StaffHRPage')),
      },
      {
        path: 'my-hr',
        lazy: lazyGuardedPage('hr-self', () => import('../../features/admin/StaffSelfHRPage')),
      },
      {
        path: 'permissions',
        lazy: lazyGuardedPage('permissions', () => import('../../features/admin/PermissionsPage')),
      },
      {
        path: 'copilot',
        lazy: lazyGuardedPage('direction-copilot', () => import('../../features/admin/DirectionCopilotPage')),
      },
      {
        path: 'intelligence',
        lazy: lazyGuardedPage('intelligence-chat', () => import('../../features/intelligence/IntelligenceChatPage')),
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
      {
        path: 'custom-modules',
        lazy: async () => {
          const { CustomModulesPage } = await import('../../features/custom-modules/CustomModulesPage')
          return { Component: () => guarded('custom-modules', <CustomModulesPage />), HydrateFallback: RouteLoading }
        },
      },
      {
        path: 'custom-modules/:moduleId',
        lazy: async () => {
          const { CustomModulePage } = await import('../../features/custom-modules/CustomModulesPage')
          return { Component: () => guarded('custom-modules', <CustomModulePage />), HydrateFallback: RouteLoading }
        },
      },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
  { path: '*', element: <NotFoundPage /> },
]
