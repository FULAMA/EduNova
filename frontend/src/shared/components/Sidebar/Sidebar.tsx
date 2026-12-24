import { Icon } from '../Icon'
import { useEffect, useRef, useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'

import { customModules, type CustomModule } from '../../../features/custom-modules/customModuleApi'
import { canAccess, type AppModule } from '../../../features/auth/permissions'
import { defaultSchoolBranding, SchoolMark, type SchoolBranding } from '../../../features/setup/school-branding'

import './Sidebar.css'

type NavigationItem = {
  label: string
  to: string
  module: AppModule
  group: string
  iconPath: string
}

type SidebarProps = {
  isMobileOpen?: boolean
  onClose?: () => void
  role?: string
  branding?: SchoolBranding
}

const navigationItems: NavigationItem[] = [
  { label: 'Tableau de bord', group: 'Accueil', to: '/app', module: 'dashboard', iconPath: 'M3 3h8v8H3z M14 3h7v5h-7z M14 12h7v9h-7z M3 14h8v7H3z' },
  { label: 'Élèves', group: 'Scolarité', to: '/app/students', module: 'students', iconPath: 'M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M10 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M20 21v-2a4 4 0 0 0-3-3.87 M16 3.13a4 4 0 0 1 0 7.75' },
  { label: 'Classes', group: 'Scolarité', to: '/app/classes', module: 'classes', iconPath: 'M3 21h18 M5 21V7l7-4 7 4v14 M9 21v-8h6v8 M9 9h.01 M15 9h.01' },
  { label: 'Notes et évaluations', group: 'Scolarité', to: '/app/academic-results', module: 'academic-results', iconPath: 'M4 4h16v16H4z M8 9h8 M8 13h5 M8 17h8' },
  { label: 'Inscriptions', group: 'Scolarité', to: '/app/enrollments', module: 'enrollments', iconPath: 'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z M14 2v6h6 M8 13h8 M8 17h8' },
  { label: 'Candidatures', group: 'Administration', to: '/app/admissions', module: 'admissions', iconPath: 'M8 3h8l4 4v14H4V3z M8 12h8 M8 16h6 M16 3v5h5' },
  { label: 'Présences', group: 'Vie scolaire', to: '/app/attendance', module: 'attendance', iconPath: 'M9 11l3 3L22 4 M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11' },
  { label: 'Finances', group: 'Finances', to: '/app/finance', module: 'finance', iconPath: 'M3 6h18v14H3z M3 10h18 M7 15h4 M3 6l2-3h14l2 3' },
  { label: 'Secrétariat', group: 'Administration', to: '/app/document-requests', module: 'document-requests', iconPath: 'M4 4h16v16H4z M8 8h8 M8 12h8 M8 16h5' },
  { label: 'Annonces', group: 'Administration', to: '/app/announcements', module: 'communications', iconPath: 'M3 11v2l3 2 12 4V5L6 9l-3 2z M6 15l2 6h4l-3-5 M18 9a3 3 0 0 1 0 6' },
  { label: 'Suivi secrétariat', group: 'Administration', to: '/app/secretariat', module: 'document-requests', iconPath: 'M4 5h16 M4 12h16 M4 19h16 M8 3v4 M16 10v4 M11 17v4' },
  { label: 'Suivi pédagogique', group: 'Vie scolaire', to: '/app/pedagogy-support', module: 'pedagogy-support', iconPath: 'M12 3l9 5-9 5-9-5 9-5z M3 12l9 5 9-5 M3 16l9 5 9-5' },
  { label: 'Mes tâches', group: 'Administration', to: '/app/my-work', module: 'secretariat-my-work', iconPath: 'M9 11l3 3L22 4 M3 5h5 M3 12h3 M3 19h3' },
  { label: 'Personnel', group: 'Administration', to: '/app/staff', module: 'staff', iconPath: 'M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M10 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M20 8v6 M17 11h6' },
  { label: 'Gestion RH', group: 'Administration', to: '/app/hr', module: 'hr', iconPath: 'M3 7h18 M5 3h14v18H5z M8 11h8 M8 15h5' },
  { label: 'Mes congés', group: 'Administration', to: '/app/my-hr', module: 'hr-self', iconPath: 'M8 2v4 M16 2v4 M3 10h18 M5 4h14a2 2 0 0 1 2 2v14H3V6a2 2 0 0 1 2-2z' },
  { label: 'Habilitations', group: 'Administration', to: '/app/permissions', module: 'permissions', iconPath: 'M12 15v2 M5 10V7a7 7 0 0 1 14 0v3 M4 10h16v11H4z' },
  { label: 'Copilote IA', group: 'Pilotage', to: '/app/copilot', module: 'direction-copilot', iconPath: 'M12 3a7 7 0 0 0-4 12.74V19h8v-3.26A7 7 0 0 0 12 3z M9 22h6 M9 19h6' },
  { label: 'Assistant EduNova', group: 'Pilotage', to: '/app/intelligence', module: 'intelligence-chat', iconPath: 'M12 2a3 3 0 0 0-3 3v1a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3z M5 10a7 7 0 0 0 14 0 M12 17v5 M8 22h8' },
  { label: 'Personnalisation', group: 'Configuration', to: '/app/branding', module: 'school-branding', iconPath: 'M12 3a9 9 0 1 0 0 18h1a2 2 0 0 0 2-2c0-1-1-2-1-3a2 2 0 0 1 2-2h2a3 3 0 0 0 3-3 8 8 0 0 0-9-8z M7.5 11h.01 M10 7.5h.01 M15 7.5h.01 M17.5 11h.01' },
  { label: 'Mise en service', group: 'Configuration', to: '/app/setup', module: 'academic-catalogues', iconPath: 'M5 12l4 4L19 6 M3 12a9 9 0 1 0 18 0 9 9 0 0 0-18 0z' },
  { label: 'Configuration scolaire', group: 'Configuration', to: '/app/academic-catalogues', module: 'academic-catalogues', iconPath: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8 M19.4 15a1.7 1.7 0 0 0 .34 1.88l.06.06-1.7 2.94-.08-.02a1.7 1.7 0 0 0-1.77.7l-.04.07h-3.4l-.04-.07a1.7 1.7 0 0 0-1.77-.7l-.08.02-1.7-2.94.06-.06A1.7 1.7 0 0 0 9.6 15l-.08-.04v-3.4l.08-.04a1.7 1.7 0 0 0-.34-1.88l-.06-.06 1.7-2.94.08.02a1.7 1.7 0 0 0 1.77-.7l.04-.07h3.4l.04.07a1.7 1.7 0 0 0 1.77.7l.08-.02 1.7 2.94-.06.06A1.7 1.7 0 0 0 19.4 11l.08.04v3.4z' },
  { label: 'Modules personnalisés', group: 'Configuration', to: '/app/custom-modules', module: 'custom-modules', iconPath: 'M3 3h8v8H3z M14 3h7v8h-7z M3 14h8v7H3z M14 14h7v7h-7z' },
  { label: 'Espace élève', group: 'Espaces personnels', to: '/app/student-portal', module: 'student-portal', iconPath: 'M3 5h18v14H3z M8 9h8 M8 13h5 M8 17h3' },
  { label: 'Espace parent', group: 'Espaces personnels', to: '/app/parent-portal', module: 'parent-portal', iconPath: 'M3 21a9 9 0 0 1 18 0 M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8' },
  { label: 'Espace enseignant', group: 'Espaces personnels', to: '/app/teacher-portal', module: 'teacher-portal', iconPath: 'M3 5h18v14H3z M7 9h10 M7 13h6 M8 19l-2 3 M16 19l2 3' },
  { label: 'Emploi du temps', group: 'Scolarité', to: '/app/timetable', module: 'timetable', iconPath: 'M8 2v4 M16 2v4 M3 10h18 M5 4h14a2 2 0 0 1 2 2v14H3V6a2 2 0 0 1 2-2z' },
]

const dailyPathsByRole: Record<string, string[]> = {
  ADMIN: ['/app', '/app/students', '/app/enrollments', '/app/attendance', '/app/finance', '/app/intelligence'],
  DIRECTION: ['/app', '/app/students', '/app/enrollments', '/app/attendance', '/app/finance', '/app/intelligence'],
  SECRETARIAT: ['/app/admissions', '/app/my-work', '/app/intelligence'],
  ACCOUNTANT: ['/app', '/app/finance', '/app/my-work', '/app/intelligence'],
  CASHIER: ['/app', '/app/finance', '/app/my-work', '/app/intelligence'],
  STUDENT: ['/app/student-portal', '/app/intelligence'],
  PARENT: ['/app/parent-portal', '/app/intelligence'],
  PROF: ['/app/teacher-portal', '/app/pedagogy-support', '/app/timetable', '/app/my-work', '/app/intelligence'],
  TEACHER: ['/app/teacher-portal', '/app/pedagogy-support', '/app/timetable', '/app/my-work', '/app/intelligence'],
}

const navigationSearchTerms: Record<string, string> = {
  '/app/students': 'ajouter créer retrouver modifier dossier fiche élève',
  '/app/classes': 'créer modifier titulaire salle',
  '/app/enrollments': 'inscrire inscription affecter transférer changement classe',
  '/app/admissions': 'candidature candidat admission pièces dossier compléter accepter refuser',
  '/app/attendance': 'appel présence absence retard justifier',
  '/app/finance': 'payer paiement frais versement reçu dette',
  '/app/document-requests': 'document attestation certificat papier secrétariat',
  '/app/hr': 'personnel paie salaire contrat',
}

export function Sidebar({
  isMobileOpen = false,
  onClose,
  role,
  branding = defaultSchoolBranding,
}: SidebarProps) {
  const [query, setQuery] = useState('')
  const [customItems, setCustomItems] = useState<CustomModule[]>([])
  useEffect(() => {
    if (!canAccess(role, 'custom-modules')) { setCustomItems([]); return }
    let current = true
    const refresh = () => { void customModules.list().then((r) => { if (current) setCustomItems(r.items) }).catch(() => undefined) }
    refresh()
    window.addEventListener('edunova:custom-modules-changed', refresh)
    return () => { current = false; window.removeEventListener('edunova:custom-modules-changed', refresh) }
  }, [role])
  const sidebarRef = useRef<HTMLElement>(null)
  const location = useLocation()

  useEffect(() => {
    if (!isMobileOpen) return

    const closeButton = sidebarRef.current?.querySelector<HTMLButtonElement>(
      '.sidebar__close',
    )
    closeButton?.focus()

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        event.preventDefault()
        onClose?.()
        document.getElementById('topbar-menu-button')?.focus()
        return
      }

      if (event.key !== 'Tab' || !sidebarRef.current) return
      const focusable = Array.from(
        sidebarRef.current.querySelectorAll<HTMLElement>(
          'a[href], button:not([disabled]), input:not([disabled]), summary',
        ),
      ).filter((element) => !element.closest('details:not([open])') || element.tagName === 'SUMMARY')
      if (focusable.length === 0) {
        event.preventDefault()
        return
      }

      const first = focusable[0]
      const last = focusable[focusable.length - 1]
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first.focus()
      }
    }

    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [isMobileOpen, onClose])

  const closeNavigation = () => {
    onClose?.()
    document.getElementById('topbar-menu-button')?.focus()
  }

  const normalize = (value: string) => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase().trim()
  const search = normalize(query)
  const searchWords = search.split(/\s+/).filter((word) => word.length > 2 && !['des', 'les', 'une', 'un', 'pour', 'avec'].includes(word))
  const allItems: NavigationItem[] = [...navigationItems.map((item) =>
    item.to === '/app/intelligence' ? { ...item, label: 'Assistant ' + branding.platform_name } : item,
  ), ...customItems.map((m) => ({
    label: m.name, group: 'Modules personnalisés', to: '/app/custom-modules/' + m.id,
    module: 'custom-modules' as const, iconPath: 'M4 4h16v16H4z M8 8h8 M8 12h8 M8 16h5',
  }))]
  const permittedItems = role === undefined
    ? allItems
    : allItems.filter((item) => canAccess(role, item.module) && !(role === 'STUDENT' && item.to === '/app'))
  const dailyPaths = dailyPathsByRole[role ?? 'ADMIN'] ?? dailyPathsByRole.ADMIN
  const dailyItems = dailyPaths
    .map((path) => permittedItems.find((item) => item.to === path))
    .filter((item): item is NavigationItem => Boolean(item))
  const otherItems = permittedItems.filter((item) => !dailyPaths.includes(item.to))

  const visibleItems = search
    ? permittedItems.filter((item) => {
      const searchableText = normalize(`${item.label} ${item.group} ${navigationSearchTerms[item.to] ?? ''}`)
      return searchableText.includes(search) || (searchWords.length > 0 && searchWords.every((word) => searchableText.includes(word)))
    })
    : permittedItems

  const currentItem = (item: NavigationItem) => item.to === '/app'
    ? location.pathname === '/app'
    : location.pathname === item.to || location.pathname.startsWith(item.to + '/')

  const renderLinks = (items: NavigationItem[]) => (
    <ul className="sidebar__list">
      {items.map((item) => (
        <li key={item.to}>
          <NavLink
            to={item.to}
            end={item.to === '/app'}
            aria-label={item.label}
            className={({ isActive }) => `sidebar__item ${isActive ? 'sidebar__item--active' : ''}`}
            onClick={() => { setQuery(''); closeNavigation() }}
          >
            <span className="sidebar__icon" aria-hidden="true"><svg viewBox="0 0 24 24" focusable="false"><path d={item.iconPath} /></svg></span>
            <span className="sidebar__label">{item.label}</span>
            <span className="sidebar__indicator" aria-hidden="true" />
          </NavLink>
        </li>
      ))}
    </ul>
  )

  const renderGroups = (items: NavigationItem[]) => Array.from(new Set(items.map((item) => item.group))).map((group) => {
    const groupedItems = items.filter((item) => item.group === group)
    const isCurrentGroup = groupedItems.some(currentItem)
    return (
      <details className="sidebar__group" key={group} open={Boolean(search) || isCurrentGroup}>
        <summary className="sidebar__section-label">
          <span>{group}</span>
          <span className="sidebar__group-count">{groupedItems.length}</span>
        </summary>
        {renderLinks(groupedItems)}
      </details>
    )
  })

  return (
    <>
      {isMobileOpen ? (
        <button
          type="button"
          className="sidebar__overlay"
          aria-label="Fermer la navigation"
          onClick={closeNavigation}
        />
      ) : null}

      <aside
        id="app-sidebar"
        ref={sidebarRef}
        className={`sidebar ${isMobileOpen ? 'sidebar--mobile-open' : ''}`}
        aria-label="Navigation principale"
      >
        <div className="sidebar__brand">
          <SchoolMark branding={branding} className="sidebar__mark sidebar__brand-image" />
          <span className="sidebar__brand-copy">
            <span className="sidebar__name" title={branding.display_name}>{branding.display_name}</span>
            <span className="sidebar__tagline">{branding.platform_name}</span>
          </span>
          <button
            type="button"
            className="sidebar__close"
            aria-label="Fermer la navigation"
            onClick={closeNavigation}
          >
            <Icon name="close" />
          </button>
        </div>

        <nav className="sidebar__navigation" data-tour-target="navigation" aria-label="Rubriques de l’établissement">
          <div className="sidebar__search">
            <label htmlFor="sidebar-search">Rechercher une action ou un espace</label>
            <div className="sidebar__search-field">
              <svg viewBox="0 0 24 24" aria-hidden="true" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 5 5" /></svg>
              <input id="sidebar-search" type="search" autoComplete="off" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Ex. ajouter un élève, payer un frais" />
              {query && <button type="button" aria-label="Effacer la recherche" onClick={() => setQuery('')}><Icon name="close" size={16} /></button>}
            </div>
          </div>
          {search ? visibleItems.length === 0 ? (
            <p className="sidebar__empty" role="status">Aucun résultat pour « {query.trim()} ». Essayez « élève », « inscription » ou « paiement ».</p>
          ) : renderGroups(visibleItems) : (
            <>
              {dailyItems.length > 0 && (
                <section className="sidebar__daily" aria-label="Accès direct">
                  <p className="sidebar__daily-title">Accès direct</p>
                  {renderLinks(dailyItems)}
                </section>
              )}
              {otherItems.length > 0 && (
                <details className="sidebar__all-modules" open={otherItems.some(currentItem)}>
                  <summary className="sidebar__section-label">
                    <span>Tous les autres modules</span>
                    <span className="sidebar__group-count">{otherItems.length}</span>
                  </summary>
                  <div className="sidebar__all-modules-content">{renderGroups(otherItems)}</div>
                </details>
              )}
            </>
          )}
        </nav>

        <div className="sidebar__footer">
          <SchoolMark branding={branding} className="sidebar__footer-mark sidebar__brand-image" />
          <span>
            <strong>{branding.platform_name}</strong>
            <small>Plateforme éducative</small>
          </span>
          <span className="sidebar__version">v0.1.0</span>
        </div>
      </aside>
    </>
  )
}

export default Sidebar
