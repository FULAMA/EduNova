import { useCallback, useContext, useEffect, useState } from 'react'

import { ApiError } from '../../shared/api/client'
import { CurrentUserContext } from '../auth/components/current-user.context'
import {
  getTeacherInterventionSummary, listMyStudentInterventions, listStudentInterventions,
  updateStudentInterventionStatus, type StudentSupportIntervention, type TeacherInterventionSummary,
} from './student-support.service'
import './TeacherSupportPage.css'

const priorityLabels: Record<string, string> = { LOW: 'Faible', MEDIUM: 'Modérée', HIGH: 'Élevée', URGENT: 'Urgente' }
const typeLabels: Record<string, string> = {
  ACADEMIC: 'Académique', ATTENDANCE: 'Assiduité', FAMILY_SUPPORT: 'Famille',
  WELLBEING: 'Bien-être', OTHER: 'Autre',
}

export default function TeacherSupportPage() {
  const user = useContext(CurrentUserContext)
  const isManagement = ['ADMIN', 'DIRECTION'].includes(user?.role || '')
  const [items, setItems] = useState<StudentSupportIntervention[]>([])
  const [summary, setSummary] = useState<TeacherInterventionSummary[]>([])
  const [outcomes, setOutcomes] = useState<Record<string, string>>({})
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busyId, setBusyId] = useState('')

  const refresh = useCallback(async () => {
    setError('')
    try {
      const [interventions, workload] = await Promise.all([
        isManagement ? listStudentInterventions() : listMyStudentInterventions(),
        isManagement ? getTeacherInterventionSummary() : Promise.resolve([]),
      ])
      setItems(interventions); setSummary(workload)
    } catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Chargement du suivi pédagogique impossible.') }
  }, [isManagement])

  useEffect(() => { queueMicrotask(() => void refresh()) }, [refresh])

  async function update(item: StudentSupportIntervention, next: 'IN_PROGRESS' | 'COMPLETED') {
    const outcome = outcomes[item.id] || ''
    if (next === 'COMPLETED' && !outcome.trim()) {
      setError('Un bilan est obligatoire pour clôturer un suivi.')
      return
    }
    setBusyId(item.id); setError(''); setMessage('')
    try {
      await updateStudentInterventionStatus(item.id, next, next === 'COMPLETED' ? outcome : undefined)
      setMessage(next === 'COMPLETED' ? 'Suivi clôturé avec bilan.' : 'Suivi démarré.')
      await refresh()
    } catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Mise à jour du suivi impossible.') }
    finally { setBusyId('') }
  }

  const planned = items.filter((item) => item.status === 'PLANNED').length
  const inProgress = items.filter((item) => item.status === 'IN_PROGRESS').length
  const completed = items.filter((item) => item.status === 'COMPLETED').length

  return <main className="teacher-support">
    <header><p className="teacher-support__eyebrow">Pédagogie · Prévention et accompagnement</p>
      <h1>Suivi pédagogique individualisé</h1>
      <p>Des actions de soutien affectées à un enseignant, avec échéance et bilan de suivi.</p></header>
    {error ? <p className="teacher-support__error" role="alert">{error}</p> : null}
    {message ? <p className="teacher-support__success" role="status">{message}</p> : null}
    <section className="teacher-support__metrics">
      <article><span>Plans affichés</span><strong>{items.length}</strong></article>
      <article><span>À démarrer</span><strong>{planned}</strong></article>
      <article><span>En cours</span><strong>{inProgress}</strong></article>
      <article><span>Terminés</span><strong>{completed}</strong></article>
    </section>
    {isManagement && summary.length ? <section className="teacher-support__panel">
      <h2>Accompagnement des enseignants</h2>
      <div className="teacher-support__table-wrap"><table><thead><tr><th>Enseignant</th><th>Planifiés</th><th>En cours</th><th>Terminés</th><th>Suivis en retard</th></tr></thead>
        <tbody>{summary.map((item) => <tr key={item.assigned_to}><td>{item.email}</td><td>{item.planned}</td><td>{item.in_progress}</td><td>{item.completed}</td><td>{item.overdue_followups}</td></tr>)}</tbody>
      </table></div>
    </section> : null}
    <section className="teacher-support__panel">
      <h2>{isManagement ? 'Tous les plans de suivi' : 'Mes élèves accompagnés'}</h2>
      {items.length ? <div className="teacher-support__list">{items.map((item) => <article key={item.id}>
        <div className="teacher-support__item">
          <div className="teacher-support__item-header"><strong>{item.student_first_name} {item.student_last_name}</strong>
            <span className={`teacher-support__status teacher-support__status--${item.status.toLowerCase()}`}>{item.status}</span></div>
          <span>{item.academic_period_name} · {typeLabels[item.intervention_type] || item.intervention_type} · Priorité {priorityLabels[item.priority] || item.priority}</span>
          <p>{item.objective}</p>
          <ul>{item.action_plan.map((action, index) => <li key={index}>{action}</li>)}</ul>
          <small>Responsable : {item.assigned_email} · Suivi prévu : {new Date(item.follow_up_date).toLocaleDateString('fr-FR')}</small>
          {item.outcome ? <p className="teacher-support__outcome"><strong>Bilan :</strong> {item.outcome}</p> : null}
        </div>
        {item.status === 'PLANNED' ? <button type="button" disabled={busyId === item.id} onClick={() => void update(item, 'IN_PROGRESS')}>Démarrer le suivi</button> : null}
        {item.status === 'IN_PROGRESS' ? <div className="teacher-support__complete">
          <label>Bilan de suivi<textarea required maxLength={2000} value={outcomes[item.id] || ''} onChange={(event) => setOutcomes((current) => ({ ...current, [item.id]: event.target.value }))} /></label>
          <button type="button" disabled={busyId === item.id || !(outcomes[item.id] || '').trim()} onClick={() => void update(item, 'COMPLETED')}>Clôturer avec bilan</button>
        </div> : null}
      </article>)}</div> : <p>Aucun plan de suivi disponible.</p>}
    </section>
    <p className="teacher-support__footnote">Les niveaux de risque sont des signaux d’accompagnement, jamais des décisions disciplinaires ou des verdicts sur l’élève. Toute action doit être validée par un professionnel de l’établissement.</p>
  </main>
}
