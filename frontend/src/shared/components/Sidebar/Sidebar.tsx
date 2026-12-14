import { useEffect, useRef } from 'react'
import { NavLink } from 'react-router-dom'

import { canAccess, type AppModule } from '../../../features/auth/permissions'

import './Sidebar.css'

type NavigationItem = {
  label: string
  to: string
  module: AppModule
  iconPath: string
}

type SidebarProps = {
  isMobileOpen?: boolean
  onClose?: () => void
  role?: string
}

const navigationItems: NavigationItem[] = [
  { label: 'Tableau de bord', to: '/app', module: 'dashboard', iconPath: 'M3 3h8v8H3z M14 3h7v5h-7z M14 12h7v9h-7z M3 14h8v7H3z' },
  { label: 'Élèves', to: '/app/students', module: 'students', iconPath: 'M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M10 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M20 21v-2a4 4 0 0 0-3-3.87 M16 3.13a4 4 0 0 1 0 7.75' },
  { label: 'Classes', to: '/app/classes', module: 'classes', iconPath: 'M3 21h18 M5 21V7l7-4 7 4v14 M9 21v-8h6v8 M9 9h.01 M15 9h.01' },
  { label: 'Inscriptions', to: '/app/enrollments', module: 'enrollments', iconPath: 'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z M14 2v6h6 M8 13h8 M8 17h8' },
  { label: 'Présences', to: '/app/attendance', module: 'attendance', iconPath: 'M9 11l3 3L22 4 M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11' },
  { label: 'Finances', to: '/app/finance', module: 'finance', iconPath: 'M3 6h18v14H3z M3 10h18 M7 15h4 M3 6l2-3h14l2 3' },
  { label: 'Configuration scolaire', to: '/app/academic-catalogues', module: 'academic-catalogues', iconPath: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8 M19.4 15a1.7 1.7 0 0 0 .34 1.88l.06.06-1.7 2.94-.08-.02a1.7 1.7 0 0 0-1.77.7l-.04.07h-3.4l-.04-.07a1.7 1.7 0 0 0-1.77-.7l-.08.02-1.7-2.94.06-.06A1.7 1.7 0 0 0 9.6 15l-.08-.04v-3.4l.08-.04a1.7 1.7 0 0 0-.34-1.88l-.06-.06 1.7-2.94.08.02a1.7 1.7 0 0 0 1.77-.7l.04-.07h3.4l.04.07a1.7 1.7 0 0 0 1.77.7l.08-.02 1.7 2.94-.06.06A1.7 1.7 0 0 0 19.4 11l.08.04v3.4z' },
  { label: 'Espace parent', to: '/app/parent-portal', module: 'parent-portal', iconPath: 'M3 21a9 9 0 0 1 18 0 M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8' },
  { label: 'Espace enseignant', to: '/app/teacher-portal', module: 'teacher-portal', iconPath: 'M3 5h18v14H3z M7 9h10 M7 13h6 M8 19l-2 3 M16 19l2 3' },
  { label: 'Emploi du temps', to: '/app/timetable', module: 'timetable', iconPath: 'M8 2v4 M16 2v4 M3 10h18 M5 4h14a2 2 0 0 1 2 2v14H3V6a2 2 0 0 1 2-2z' },
]

export function Sidebar({
  isMobileOpen = false,
  onClose,
  role,
}: SidebarProps) {
  const sidebarRef = useRef<HTMLElement>(null)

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
          'a[href], button:not([disabled])',
        ),
      )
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

  const visibleItems =
    role === undefined
      ? navigationItems
      : navigationItems.filter((item) => canAccess(role, item.module))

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
          <span className="sidebar__mark" aria-hidden="true">E</span>
          <span className="sidebar__brand-copy">
            <span className="sidebar__name">EduNova</span>
            <span className="sidebar__tagline">GESTION SCOLAIRE</span>
          </span>
          <button
            type="button"
            className="sidebar__close"
            aria-label="Fermer la navigation"
            onClick={closeNavigation}
          >
            ×
          </button>
        </div>

        <nav className="sidebar__navigation">
          <p className="sidebar__section-label">Espace de travail</p>
          <ul className="sidebar__list">
            {visibleItems.map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  end={item.to === '/app'}
                  aria-label={item.label}
                  className={({ isActive }) =>
                    `sidebar__item ${isActive ? 'sidebar__item--active' : ''}`
                  }
                  onClick={closeNavigation}
                >
                  <span className="sidebar__icon" aria-hidden="true">
                    <svg viewBox="0 0 24 24" focusable="false">
                      <path d={item.iconPath} />
                    </svg>
                  </span>
                  <span className="sidebar__label">{item.label}</span>
                  <span className="sidebar__indicator" aria-hidden="true" />
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>

        <div className="sidebar__footer">
          <span className="sidebar__footer-mark" aria-hidden="true">E</span>
          <span>
            <strong>EduNova</strong>
            <small>Plateforme éducative</small>
          </span>
          <span className="sidebar__version">v0.1.0</span>
        </div>
      </aside>
    </>
  )
}

export default Sidebar