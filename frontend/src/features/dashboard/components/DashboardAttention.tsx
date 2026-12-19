import { Link } from 'react-router-dom'
import { canAccess, type AppModule } from '../../auth/permissions'
import { formatMoney } from '../../../shared/utils/format'
import type { DirectionDashboardData } from '../types/dashboard.types'
import { DashboardGlyph, type DashboardGlyphName } from './DashboardGlyph'
import './DashboardAttention.css'

type Attention = {
  title: string
  description: string
  icon: DashboardGlyphName
  module: AppModule
  to: string
  action: string
}

export function DashboardAttention({ data, role }: { data: DirectionDashboardData; role?: string }) {
  const insights = data.insights
  const items: Attention[] = []

  if (insights?.multiple_class_students && insights.multiple_class_students > 0) {
    const count = insights.multiple_class_students
    items.push({
      title: `${count} élève${count > 1 ? 's' : ''} dans plusieurs classes`,
      description: 'Vérifiez les affectations actives de l’année de référence.',
      icon: 'classes', module: 'enrollments', to: '/app/enrollments', action: 'Voir les inscriptions',
    })
  }
  if (insights?.unassigned_students && insights.unassigned_students > 0) {
    const count = insights.unassigned_students
    items.push({
      title: `${count} élève${count > 1 ? 's' : ''} sans classe`,
      description: 'Des élèves actifs n’ont pas d’affectation pour l’année de référence.',
      icon: 'students', module: 'enrollments', to: '/app/enrollments', action: 'Voir les inscriptions',
    })
  }
  if (insights?.overdue_charges && insights.overdue_charges > 0) {
    const count = insights.overdue_charges
    const amounts = insights.overdue_amounts
      .map((item) => formatMoney(String(item.amount), item.currency)).join(' · ')
    items.push({
      title: `${count} frais échus non réglés`,
      description: amounts ? `Solde échu restant, toutes dates confondues · ${amounts}` : 'Des frais échus restent à régler.',
      icon: 'finance', module: 'finance', to: '/app/finance', action: 'Voir les finances',
    })
  }
  if (insights?.reference_year_status === 'DRAFT') {
    items.push({
      title: 'Année de référence en brouillon',
      description: 'Les affectations existent sur une année qui n’est pas encore active. Confirmez l’année à utiliser.',
      icon: 'calendar', module: 'academic-catalogues', to: '/app/academic-catalogues', action: 'Vérifier les années',
    })
  } else if (insights?.reference_year_in_progress === false) {
    items.push({
      title: 'Année de référence hors période',
      description: 'La date du jour se situe hors des dates de l’année utilisée pour les effectifs.',
      icon: 'calendar', module: 'academic-catalogues', to: '/app/academic-catalogues', action: 'Vérifier les années',
    })
  }
  if (data.academic_available !== false && !data.academic_year_label) {
    items.push({
      title: 'Année de référence absente',
      description: 'Les effectifs par classe ne peuvent pas être établis sans année de référence.',
      icon: 'calendar', module: 'academic-catalogues', to: '/app/academic-catalogues', action: 'Configurer la scolarité',
    })
  }

  const incomplete = !insights || data.academic_available === false || data.finance_available === false ||
    insights.unassigned_students === null || insights.multiple_class_students === null ||
    insights.overdue_charges === null

  return (
    <section className="dashboard-attention" aria-labelledby="dashboard-attention-title">
      <div className="dashboard-attention__heading">
        <div>
          <p className="dashboard-attention__eyebrow">Suivi opérationnel</p>
          <h2 id="dashboard-attention-title">À vérifier</h2>
        </div>
        <span className="dashboard-attention__count">{items.length} point{items.length > 1 ? 's' : ''}</span>
      </div>
      {items.length > 0 ? (
        <ul className="dashboard-attention__list">
          {items.map((item) => (
            <li className="dashboard-attention__item" key={item.title}>
              <span className="dashboard-attention__icon"><DashboardGlyph name={item.icon} /></span>
              <div className="dashboard-attention__copy">
                <strong>{item.title}</strong>
                <p>{item.description}</p>
                {canAccess(role, item.module) && (
                  <Link to={item.to}>{item.action} <DashboardGlyph name="arrow" /></Link>
                )}
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="dashboard-attention__empty">
          {incomplete ? 'Les indicateurs disponibles ne signalent aucun écart.' : 'Aucun écart repéré dans les indicateurs suivis.'}
        </p>
      )}
      {incomplete && <p className="dashboard-attention__note">Analyse partielle, certains indicateurs sont indisponibles.</p>}
    </section>
  )
}
