import { formatDate } from '../../../../shared/utils/format'
import { SchoolMark, type SchoolBrandingValues } from '../../../setup/school-branding'
import './DashboardHeader.css'

type DashboardHeaderProps = {
  title?: string
  description?: string
  schoolName?: string
  branding?: SchoolBrandingValues
  academicYear?: string | null
  asOfDate?: string | null
  coverage?: { assigned: number; total: number } | null
  state?: 'loading' | 'complete' | 'partial' | 'error'
}

export function DashboardHeader({
  title = 'Tableau de bord',
  description = 'Vue d’ensemble de l’établissement.',
  schoolName,
  branding,
  academicYear,
  asOfDate,
  coverage,
  state = 'complete',
}: DashboardHeaderProps) {
  const percentage = coverage && coverage.total > 0
    ? Math.max(0, Math.min(100, Math.round(coverage.assigned / coverage.total * 100)))
    : null
  const status = {
    loading: 'Chargement des indicateurs',
    complete: 'Données de l’établissement',
    partial: 'Données partielles',
    error: 'Indicateurs indisponibles',
  }[state]

  return (
    <header className="dashboard-header">
      <div className="dashboard-header__copy">
        <p className="dashboard-header__eyebrow">
          {branding?.logo_url
            ? <SchoolMark branding={branding} className="dashboard-header__school-mark" />
            : <span className="dashboard-header__dot" aria-hidden="true" />}
          {branding?.display_name || schoolName || 'Administration'}
        </p>
        <h1 className="dashboard-header__title">{title}</h1>
        <p className="dashboard-header__description">{description}</p>
        <div className="dashboard-header__meta">
          <span className={`dashboard-header__status dashboard-header__status--${state}`}>{status}</span>
          {academicYear && <span>Année {academicYear}</span>}
          {asOfDate && <span>Au {formatDate(asOfDate)}</span>}
        </div>
      </div>
      {percentage !== null && coverage && (
        <div className="dashboard-header__coverage"
          aria-label={`${coverage.assigned} élèves affectés sur ${coverage.total} élèves actifs`}
          role="img">
          <div className="dashboard-header__ring">
            <svg viewBox="0 0 100 100" aria-hidden="true">
              <circle className="dashboard-header__ring-track" cx="50" cy="50" r="41" />
              <circle className="dashboard-header__ring-value" cx="50" cy="50" r="41"
                pathLength="100" strokeDasharray={`${percentage} 100`} />
            </svg>
            <strong>{percentage}<small> %</small></strong>
          </div>
          <span>Affectation des élèves</span>
          <small>{coverage.assigned} sur {coverage.total} élèves actifs</small>
        </div>
      )}
    </header>
  )
}
