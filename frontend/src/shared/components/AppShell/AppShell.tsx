import { useCallback, useContext, useEffect, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'

import { CurrentUserContext } from '../../../features/auth/components/current-user.context'
import { Sidebar } from '../Sidebar/Sidebar'
import { Topbar } from '../Topbar/Topbar'
import FirstRunTour from '../../../features/guide/FirstRunTour'
import { SchoolBrandingProvider, schoolTheme, useSchoolBranding } from '../../../features/setup/school-branding'

import './AppShell.css'

const PAGE_TITLES: Array<[RegExp, string]> = [
  [/^\/app\/guide$/, 'Guide utilisateur'],
  [/^\/app\/students\/[^/]+$/, 'Dossier élève'],
  [/^\/app\/students/, 'Élèves'],
  [/^\/app\/branding/, 'Personnalisation'],
  [/^\/app\/setup/, 'Mise en service'],
  [/^\/app\/academic-catalogues/, 'Catalogues académiques'],
  [/^\/app\/academic-results/, 'Notes et évaluations'],
  [/^\/app\/classes/, 'Classes'],
  [/^\/app\/enrollments/, 'Inscriptions'],
  [/^\/app\/attendance/, 'Présences'],
  [/finance-intelligence/, 'Intelligence financière'],
  [/^\/app\/finance/, 'Finances'],
  [/^\/app\/document-requests/, 'Demandes administratives'],
  [/secretariat/, 'Suivi du secrétariat'],
  [/^\/app\/staff/, 'Personnel et accès'],
  [/my-hr/, 'Mes congés'],
  [/my-work/, 'Mes tâches administratives'],
  [/pedagogy-support/, 'Suivi pédagogique'],
  [/permissions/, 'Habilitations'],
  [/copilot/, 'Copilote IA de direction'],
  [/intelligence/, 'Assistant'],
  [/hr/, 'Gestion RH'],
  [/^\/app\/parent-portal/, 'Portail parent'],
  [/^\/app\/student-portal/, 'Portail élève'],
  [/^\/app\/teacher-portal/, 'Portail enseignant'],
  [/^\/app\/timetable/, 'Emploi du temps'],
  [/^\/app/, 'Tableau de bord'],
]

function titleForPath(pathname: string): string {
  return PAGE_TITLES.find(([pattern]) => pattern.test(pathname))?.[1] ?? 'Espace de gestion'
}

export function AppShell() {
  return <SchoolBrandingProvider><BrandedShell /></SchoolBrandingProvider>
}

function BrandedShell() {
  const { branding } = useSchoolBranding()
  const user = useContext(CurrentUserContext)
  const location = useLocation()
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false)
  const [searchRequest, setSearchRequest] = useState(0)
  const [isOffline, setIsOffline] = useState(() => !navigator.onLine)

  useEffect(() => {
    document.title = titleForPath(location.pathname) + ' · ' + branding.platform_name
  }, [location.pathname, branding.platform_name])

  useEffect(() => {
    const updateConnection = () => setIsOffline(!navigator.onLine)
    window.addEventListener('online', updateConnection)
    window.addEventListener('offline', updateConnection)
    return () => {
      window.removeEventListener('online', updateConnection)
      window.removeEventListener('offline', updateConnection)
    }
  }, [])

  const openNavigationSearch = useCallback(() => {
    if (typeof window.matchMedia === 'function' && window.matchMedia('(max-width: 767px)').matches) {
      setIsMobileMenuOpen(true)
    }
    setSearchRequest((request) => request + 1)
  }, [])

  useEffect(() => {
    function handleShortcut(event: KeyboardEvent) {
      if (!event.defaultPrevented && (event.ctrlKey || event.metaKey) && !event.altKey && !event.shiftKey && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        openNavigationSearch()
      }
    }
    document.addEventListener('keydown', handleShortcut)
    return () => document.removeEventListener('keydown', handleShortcut)
  }, [openNavigationSearch])

  useEffect(() => {
    if (!searchRequest) return
    const frame = window.requestAnimationFrame(() => {
      const field = document.getElementById('sidebar-search') as HTMLInputElement | null
      field?.focus()
      field?.select()
    })
    return () => window.cancelAnimationFrame(frame)
  }, [searchRequest])

  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return
    const desktop = window.matchMedia('(min-width: 768px)')
    if (typeof desktop.addEventListener !== 'function') return
    const closeMobileOnDesktop = () => { if (desktop.matches) setIsMobileMenuOpen(false) }
    desktop.addEventListener('change', closeMobileOnDesktop)
    return () => desktop.removeEventListener('change', closeMobileOnDesktop)
  }, [])

  const openMobileMenu = useCallback(() => setIsMobileMenuOpen(true), [])
  const closeMobileMenu = useCallback(() => setIsMobileMenuOpen(false), [])

  return (
    <div className="app-shell" style={schoolTheme(branding)}>
      <a className="app-shell__skip-link" href="#main-content">
        Aller au contenu principal
      </a>
      <Sidebar
        isMobileOpen={isMobileMenuOpen}
        onClose={closeMobileMenu}
        role={user?.role}
        branding={branding}
      />

      <div className="app-shell__content">
        <Topbar
          pageTitle={titleForPath(location.pathname)}
          platformName={branding.platform_name}
          onMenuOpen={openMobileMenu}
          onSearch={openNavigationSearch}
          isMenuOpen={isMobileMenuOpen}
        />

        {isOffline ? (
          <p className="app-shell__offline-banner" role="status" aria-live="polite">
            Hors connexion. Les informations scolaires privées ne sont pas enregistrées sur cet appareil.
          </p>
        ) : null}

        <main className="app-shell__main" id="main-content" data-tour-target="workspace">
          <Outlet />
        </main>
        {user ? <FirstRunTour /> : null}
      </div>
    </div>
  )
}
