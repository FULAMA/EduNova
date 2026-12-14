import { lazy, Suspense } from 'react'
import { Navigate } from 'react-router-dom'

import { useCurrentUser } from '../../features/auth/components/useCurrentUser'
import { canAccess } from '../../features/auth/permissions'

const DashboardPage = lazy(() => import('../../features/dashboard/pages/DashboardPage'))
const StudentPortalPage = lazy(() => import('../../features/students/pages/StudentPortalPage/StudentPortalPage'))

function PageLoading() {
  return (
    <div role="status" aria-live="polite" className="page-loading">
      Chargement de votre espace…
    </div>
  )
}

export function HomePage() {
  const user = useCurrentUser()

  if (user.role === 'STUDENT') {
    return (
      <Suspense fallback={<PageLoading />}>
        <StudentPortalPage />
      </Suspense>
    )
  }
  if (user.role === 'PARENT') return <Navigate to="/app/parent-portal" replace />
  if (user.role === 'PROF' || user.role === 'TEACHER') {
    return <Navigate to="/app/teacher-portal" replace />
  }
  if (user.role === 'ADMIN' || user.role === 'DIRECTION') {
    return (
      <Suspense fallback={<PageLoading />}>
        <DashboardPage />
      </Suspense>
    )
  }

  // Les rôles financiers exclusifs (ACCOUNTANT, CASHIER) arrivent directement sur leur espace.
  if (canAccess(user.role, 'finance')) {
    return <Navigate to="/app/finance" replace />
  }

  return (
    <section role="alert">
      <h1>Aucun espace disponible</h1>
      <p>Votre rôle n'a pas encore d'écran associé dans cette application.</p>
    </section>
  )
}
