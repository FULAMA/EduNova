import type { ReactNode } from 'react'
import { NavLink } from 'react-router-dom'

import { canAccess, type AppModule } from '../../../features/auth/permissions'

import './Sidebar.css'

type NavigationItem = {
  label: string
  to: string
  module: AppModule
  icon: ReactNode
}

type SidebarProps = {
  isMobileOpen?: boolean
  onClose?: () => void
  role?: string
}

function NavIcon({ children }: { children: ReactNode }) {
  return (
    <svg
      width="17"
      height="17"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  )
}

const navigationItems: NavigationItem[] = [
  {
    label: 'Tableau de bord',
    to: '/app',
    module: 'dashboard',
    icon: (
      <NavIcon>
        <rect x="3" y="3" width="7" height="9" rx="1" />
        <rect x="14" y="3" width="7" height="5" rx="1" />
        <rect x="14" y="12" width="7" height="9" rx="1" />
        <rect x="3" y="16" width="7" height="5" rx="1" />
      </NavIcon>
    ),
  },
  {
    label: 'Élèves',
    to: '/app/students',
    module: 'students',
    icon: (
      <NavIcon>
        <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
        <circle cx="9" cy="7" r="4" />
        <path d="M22 21v-2a4 4 0 0 0-3-3.87" />
        <path d="M16 3.13a4 4 0 0 1 0 7.75" />
      </NavIcon>
    ),
  },
  {
    label: 'Classes',
    to: '/app/classes',
    module: 'classes',
    icon: (
      <NavIcon>
        <path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20" />
      </NavIcon>
    ),
  },
  {
    label: 'Inscriptions',
    to: '/app/enrollments',
    module: 'enrollments',
    icon: (
      <NavIcon>
        <rect x="8" y="2" width="8" height="4" rx="1" />
        <path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2" />
        <path d="M9 12h6" />
        <path d="M9 16h6" />
      </NavIcon>
    ),
  },
  {
    label: 'Présences',
    to: '/app/attendance',
    module: 'attendance',
    icon: (
      <NavIcon>
        <path d="M9 11l3 3L22 4" />
        <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11" />
      </NavIcon>
    ),
  },
  {
    label: 'Finances',
    to: '/app/finance',
    module: 'finance',
    icon: (
      <NavIcon>
        <rect x="2" y="5" width="20" height="14" rx="2" />
        <path d="M2 10h20" />
      </NavIcon>
    ),
  },
  {
    label: 'Configuration scolaire',
    to: '/app/academic-catalogues',
    module: 'academic-catalogues',
    icon: (
      <NavIcon>
        <path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z" />
        <circle cx="12" cy="12" r="3" />
      </NavIcon>
    ),
  },
  {
    label: 'Espace parent',
    to: '/app/parent-portal',
    module: 'parent-portal',
    icon: (
      <NavIcon>
        <path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
        <polyline points="9 22 9 12 15 12 15 22" />
      </NavIcon>
    ),
  },
  {
    label: 'Espace enseignant',
    to: '/app/teacher-portal',
    module: 'teacher-portal',
    icon: (
      <NavIcon>
        <path d="M22 10v6M2 10l10-5 10 5-10 5z" />
        <path d="M6 12v5c3 3 9 3 12 0v-5" />
      </NavIcon>
    ),
  },
]

export function Sidebar({
  isMobileOpen = false,
  onClose,
  role,
}: SidebarProps) {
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
          onClick={onClose}
        />
      ) : null}

      <aside
        className={`sidebar ${isMobileOpen ? 'sidebar--mobile-open' : ''}`}
        aria-label="Navigation principale"
      >
        <div className="sidebar__brand">
          <span className="sidebar__mark" aria-hidden="true">
            E
          </span>

          <div className="sidebar__brand-copy">
            <span className="sidebar__name">EduNova</span>
            <span className="sidebar__subtitle">Gestion scolaire</span>
          </div>

          <button
            type="button"
            className="sidebar__close"
            aria-label="Fermer la navigation"
            onClick={onClose}
          >
            ×
          </button>
        </div>

        <nav className="sidebar__navigation">
          <p className="sidebar__section-label">Navigation</p>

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
                  onClick={onClose}
                >
                  <span className="sidebar__icon" aria-hidden="true">
                    {item.icon}
                  </span>
                  <span className="sidebar__label">{item.label}</span>
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>

        <div className="sidebar__footer">
          <span className="sidebar__version">EduNova v0.1.0</span>
        </div>
      </aside>
    </>
  )
}

export default Sidebar
