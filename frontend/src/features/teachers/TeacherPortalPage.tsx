import { useCallback, useEffect, useState } from 'react'

import { ApiError } from '../../shared/api/client'
import { PageHeader } from '../../shared/components/PageHeader/PageHeader'
import { getMyTeacherAssignments, type TeacherAssignment } from './teacher-portal.service'
import { TeacherClassWorkPanel } from './TeacherClassWorkPanel'
import '../../shared/styles/portals.css'

import './TeacherPortalPage.css'

export default function TeacherPortalPage() {
  const [assignments, setAssignments] = useState<TeacherAssignment[]>([])
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading')
  const [errorMessage, setErrorMessage] = useState('')

  const requestAssignments = useCallback(() => {
    void getMyTeacherAssignments()
      .then((rows) => {
        setAssignments(rows)
        setStatus('ready')
      })
      .catch((reason: unknown) => {
        setStatus('error')
        setErrorMessage(reason instanceof ApiError && reason.status === 401
          ? 'Votre session a expiré. Reconnectez-vous.'
          : 'Les affectations ne sont pas disponibles. Vérifiez votre connexion ou contactez la direction.')
      })
  }, [])

  useEffect(() => { requestAssignments() }, [requestAssignments])

  function retry() {
    setStatus('loading')
    requestAssignments()
  }

  return (
    <section className="portal-content" aria-labelledby="teacher-portal-title">
      <PageHeader titleId="teacher-portal-title" eyebrow="Enseignant - EduNova" title="Espace enseignant" description="Consultez vos affectations dans l'etablissement actif." />
      {status === 'loading' ? <p aria-busy="true">Chargement des affectations…</p> : null}
      {status === 'error' ? (
        <div role="alert">
          <p>{errorMessage}</p>
          <button type="button" onClick={retry}>Réessayer</button>
        </div>
      ) : null}
      {status === 'ready' && assignments.length === 0 ? (
        <p role="status">Aucune affectation active n’est enregistrée pour votre compte.</p>
      ) : null}
      {status === 'ready' && assignments.length > 0 ? (
        <>
          <p>{assignments.length} affectation{assignments.length === 1 ? '' : 's'} enregistrée{assignments.length === 1 ? '' : 's'}.</p>
          <ul className="portal-content__list">
            {assignments.map((assignment) => (
              <li className="portal-content__item" key={`${assignment.academic_year_id}-${assignment.academic_class_id}-${assignment.subject_id}`}>
                <h2>{assignment.subject_label ?? 'Matière indisponible'}</h2>
                <p>Classe : {assignment.academic_class_label ?? 'Libellé indisponible'}</p>
                <p>Année scolaire : {assignment.academic_year_label ?? 'Libellé indisponible'}</p>
                <p>Attribuée le {new Date(assignment.assigned_at).toLocaleDateString('fr-FR')}</p>
                <TeacherClassWorkPanel assignment={assignment} />
              </li>
            ))}
          </ul>
        </>
      ) : null}
    </section>
  )
}
