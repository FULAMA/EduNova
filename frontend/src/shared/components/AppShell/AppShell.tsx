import { useCallback, useContext, useEffect, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'

import { CurrentUserContext } from '../../../features/auth/components/current-user.context'
import { Sidebar } from '../Sidebar/Sidebar'
import { Topbar } from '../Topbar/Topbar'

import './AppShell.css'

const PAGE_TITLES: Array<[RegExp, string]> = [
  [/^\/app\/students\/[^/]+$/, 'Dossier élève'],
  [/^\/app\/students/, 'Élèves'],
  [/^\/app\/academic-catalogues/, 'Catalogues académiques'],
  [/^\/app\/classes/, 'Classes'],
  [/^\/app\/enrollments/, 'Inscriptions'],
  [/^\/app\/attendance/, 'Présences'],
  [/^\/app\/finance/, 'Finances'],
  [/^\/app\/parent-portal/, 'Portail parent'],
  [/^\/app\/student-portal/, 'Portail élève'],
  [/^\/app\/teacher-portal/, 'Portail enseignant'],
  [/^\/app\/timetable/, 'Emploi du temps'],
  [/^\/app/, 'Tableau de bord'],
]

function titleForPath(pathname: string): string {
  const match = PAGE_TITLES.find(([pattern]) => pattern.test(pathname))
  return match ? `${match[1]} · EduNova` : 'EduNova'
}

export function AppShell() {
  const user = useContext(CurrentUserContext)
  const location = useLocation()
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false)
  const [isOffline, setIsOffline] = useState(() => !navigator.onLine)

  useEffect(() => {
    document.title = titleForPath(location.pathname)
  }, [location.pathname])

  useEffect(() => {
    const updateConnection = () => setIsOffline(!navigator.onLine)
    window.addEventListener('online', updateConnection)
    window.addEventListener('offline', updateConnection)
    return () => {
      window.removeEventListener('online', updateConnection)
      window.removeEventListener('offline', updateConnection)
    }
  }, [])

  const openMobileMenu = useCallback(() => setIsMobileMenuOpen(true), [])
  const closeMobileMenu = useCallback(() => setIsMobileMenuOpen(false), [])

  return (
    <div className="app-shell">
      <a className="app-shell__skip-link" href="#main-content">
        Aller au contenu principal
      </a>
      <Sidebar
        isMobileOpen={isMobileMenuOpen}
        onClose={closeMobileMenu}
        role={user?.role}
      />

      <div className="app-shell__content">
        <Topbar onMenuOpen={openMobileMenu} isMenuOpen={isMobileMenuOpen} />

        {isOffline ? (
          <p className="app-shell__offline-banner" role="status" aria-live="polite">
            Hors connexion. Les informations scolaires privées ne sont pas enregistrées sur cet appareil.
          </p>
        ) : null}

        <main className="app-shell__main" id="main-content">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
