import { useState } from 'react'
import { Link } from 'react-router-dom'

import { canAccess, type AppModule } from '../../../auth/permissions'

import './QuickActions.css'

interface QuickAction {
  module: AppModule
  to: string
  label: string
  description: string
  icon: 'students' | 'classes' | 'enrollments' | 'attendance' | 'finance' | 'catalogues'
}

const ACTIONS: QuickAction[] = [
  {
    module: 'students',
    to: '/app/students',
    label: 'Gérer les élèves',
    description: 'Consulter et mettre à jour les dossiers',
    icon: 'students',
  },
  {
    module: 'enrollments',
    to: '/app/enrollments',
    label: 'Traiter les inscriptions',
    description: 'Inscrire un élève ou gérer un transfert',
    icon: 'enrollments',
  },
  {
    module: 'attendance',
    to: '/app/attendance',
    label: 'Faire l’appel',
    description: 'Enregistrer les présences du jour',
    icon: 'attendance',
  },
  {
    module: 'finance',
    to: '/app/finance',
    label: 'Gérer les finances',
    description: 'Gérer les frais, encaissements et reçus',
    icon: 'finance',
  },
  {
    module: 'classes',
    to: '/app/classes',
    label: 'Gérer les classes',
    description: 'Consulter les effectifs et titulaires',
    icon: 'classes',
  },
  {
    module: 'academic-catalogues',
    to: '/app/academic-catalogues',
    label: 'Configurer la scolarité',
    description: 'Gérer les matières et périodes scolaires',
    icon: 'catalogues',
  },
]

const ICON_PATHS: Record<QuickAction['icon'], string> = {
  students:
    'M12 12a4 4 0 1 0-4-4 4 4 0 0 0 4 4Zm-7 8a7 7 0 0 1 14 0Z',
  classes:
    'M4 5h16v4H4Zm0 6h7v8H4Zm9 0h7v8h-7Z',
  enrollments:
    'M6 3h9l5 5v13H6Zm9 0v5h5M9 13h8M9 17h8M9 9h3',
  attendance:
    'M9 6h11M9 12h11M9 18h11M4 6l1.2 1.2L7.5 5M4 12l1.2 1.2L7.5 11M4 18l1.2 1.2L7.5 17',
  finance:
    'M12 3v18M8 7h6a3 3 0 0 1 0 6H9a3 3 0 0 0 0 6h7',
  catalogues:
    'M5 4h6a3 3 0 0 1 3 3v13a3 3 0 0 0-3-3H5Zm14 0h-3a3 3 0 0 0-2 .8V20a3 3 0 0 1 2-.8h3Z',
}

export function QuickActions({ role }: { role: string | undefined }) {
  const [expanded, setExpanded] = useState(false)
  const visible = ACTIONS.filter((action) => canAccess(role, action.module))

  if (visible.length === 0) return null

  return (
    <nav className="quick-actions" aria-label="Actions rapides">
      <div className="quick-actions__heading">
        <div>
          <p className="quick-actions__eyebrow">Raccourcis</p>
          <h2 className="quick-actions__title">Actions courantes</h2>
        </div>
        {visible.length > 4 && (
          <button type="button" className="quick-actions__expand" aria-expanded={expanded}
            onClick={() => setExpanded(!expanded)}>
            {expanded ? 'Réduire' : 'Toutes les actions'}
          </button>
        )}
      </div>
      <ul className="quick-actions__list">
        {(expanded ? visible : visible.slice(0, 4)).map((action) => (
          <li key={action.module}>
            <Link className="quick-actions__item" to={action.to}>
              <svg
                className="quick-actions__icon"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d={ICON_PATHS[action.icon]} />
              </svg>
              <span className="quick-actions__text">
                <span className="quick-actions__label">{action.label}</span>
                <span className="quick-actions__description">{action.description}</span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}
