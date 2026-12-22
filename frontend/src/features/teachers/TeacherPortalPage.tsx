import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { ApiError } from '../../shared/api/client'
import { useSchoolBranding } from '../setup/school-branding'
import {
  getMyAssignedClassStudents,
  getMyTeacherAssignments,
  type TeacherAssignment,
  type TeacherRosterStudent,
} from './teacher-portal.service'
import TeacherAttendancePanel from './TeacherAttendancePanel'
import PublishedAnnouncements from '../communications/PublishedAnnouncements'

import './TeacherPortalPage.css'
import TeacherAssessmentPanel from './TeacherAssessmentPanel'

function getAssignmentKey(assignment: TeacherAssignment): string {
  return `${assignment.academic_year_id}-${assignment.academic_class_id}-${assignment.subject_id}`
}

export default function TeacherPortalPage() {
  const { branding } = useSchoolBranding()
  const [assignments, setAssignments] = useState<TeacherAssignment[]>([])
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading')
  const [errorMessage, setErrorMessage] = useState('')
  const [selectedAssignment, setSelectedAssignment] = useState<TeacherAssignment | null>(null)
  const [assessmentAssignment, setAssessmentAssignment] = useState<TeacherAssignment | null>(null)
  const [roster, setRoster] = useState<TeacherRosterStudent[]>([])
  const [rosterStatus, setRosterStatus] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')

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

  const selectedAssignmentKey = selectedAssignment ? getAssignmentKey(selectedAssignment) : null
  const assessmentAssignmentKey = assessmentAssignment ? getAssignmentKey(assessmentAssignment) : null

  async function openRoster(assignment: TeacherAssignment) {
    setSelectedAssignment(assignment)
    setRoster([])
    setRosterStatus('loading')
    try {
      const students = await getMyAssignedClassStudents(
        assignment.academic_class_id,
        assignment.academic_year_id,
      )
      setRoster(students)
      setRosterStatus('ready')
    } catch {
      setRosterStatus('error')
    }
  }

  return (
    <section className="teacher-portal" aria-labelledby="teacher-portal-title">
      <p className="teacher-portal__eyebrow">{branding.platform_name} · Équipe pédagogique</p>
      <h1 id="teacher-portal-title">Espace enseignant</h1>
      <p>Vos affectations dans l’établissement actif.</p>
      <PublishedAnnouncements />
      {status === 'loading' ? <p role="status" aria-live="polite" aria-busy="true">Chargement de vos affectations…</p> : null}
      {status === 'error' ? (
        <div role="alert">
          <p>{errorMessage}</p>
          <button type="button" onClick={retry}>Réessayer</button>
          {errorMessage.includes('session a expiré') ? (
            <Link to="/login" state={{ from: { pathname: '/app/teacher-portal' } }}>Se reconnecter à mon portail</Link>
          ) : null}
        </div>
      ) : null}
      {status === 'ready' && assignments.length === 0 ? (
        <div className="teacher-portal__empty" role="status">
          <h2>Aucune classe ne vous est encore attribuée</h2>
          <p>Demandez à la direction de vérifier votre rôle enseignant et votre affectation à une classe, une matière et une année scolaire active.</p>
          <p>Une fois l’affectation enregistrée, revenez ici : vos classes et votre carnet de notes s’afficheront automatiquement.</p>
        </div>
      ) : null}
      {status === 'ready' && assignments.length > 0 ? (
        <>
          <p role="status" aria-live="polite">{assignments.length} affectation{assignments.length === 1 ? '' : 's'} enregistrée{assignments.length === 1 ? '' : 's'}. Choisissez une action pour commencer.</p>
          <ul className="teacher-portal__list" aria-label="Mes affectations pédagogiques">
            {assignments.map((assignment) => (
              <li className="teacher-portal__card" key={getAssignmentKey(assignment)}>
                <h2>{assignment.subject_label ?? 'Matière indisponible'}</h2>
                <p>Classe : {assignment.academic_class_label ?? 'Libellé indisponible'}</p>
                <p>Année scolaire : {assignment.academic_year_label ?? 'Libellé indisponible'}</p>
                <p>Attribuée le {new Date(assignment.assigned_at).toLocaleDateString('fr-FR')}</p>
                <div className="teacher-portal__actions">
                  <button
                    type="button"
                    aria-expanded={assessmentAssignmentKey === getAssignmentKey(assignment)}
                    aria-controls={assessmentAssignmentKey === getAssignmentKey(assignment) ? 'teacher-assessments-panel' : undefined}
                    onClick={() => setAssessmentAssignment((current) => (
                      current && getAssignmentKey(current) === getAssignmentKey(assignment) ? null : assignment
                    ))}
                  >
                    {assessmentAssignmentKey === getAssignmentKey(assignment) ? 'Fermer les évaluations' : 'Évaluations individuelles'}
                  </button>
                  <button
                    type="button"
                    aria-expanded={selectedAssignmentKey === getAssignmentKey(assignment)}
                    aria-controls={selectedAssignmentKey === getAssignmentKey(assignment) ? 'teacher-roster-panel' : undefined}
                    aria-label={`${selectedAssignmentKey === getAssignmentKey(assignment) ? 'Masquer' : 'Consulter'} les élèves de ${assignment.academic_class_label ?? 'la classe'}`}
                    onClick={() => {
                      if (selectedAssignmentKey === getAssignmentKey(assignment)) {
                        setSelectedAssignment(null)
                        setRosterStatus('idle')
                      } else {
                        void openRoster(assignment)
                      }
                    }}
                  >
                    {selectedAssignmentKey === getAssignmentKey(assignment) ? 'Masquer les élèves' : 'Consulter les élèves'}
                  </button>
                </div>
              </li>
            ))}
          </ul>
          <TeacherAttendancePanel assignments={assignments} />
          {selectedAssignment ? (
            <section
              className="teacher-portal__roster"
              id="teacher-roster-panel"
              aria-labelledby="teacher-roster-title"
              aria-busy={rosterStatus === 'loading'}
            >
              <h2 id="teacher-roster-title">Élèves · {selectedAssignment.academic_class_label ?? 'Classe'}</h2>
              {rosterStatus === 'loading' ? <p role="status" aria-live="polite" aria-busy="true">Chargement de la liste des élèves…</p> : null}
              {rosterStatus === 'error' ? (
                <div role="alert">
                  <p>Impossible de charger cette liste. Vérifiez votre connexion puis réessayez.</p>
                  <button type="button" onClick={() => void openRoster(selectedAssignment)}>Recharger la liste</button>
                </div>
              ) : null}
              {rosterStatus === 'ready' && roster.length === 0 ? <p role="status">Aucun élève actif n’est affecté à cette classe pour cette année.</p> : null}
              {rosterStatus === 'ready' && roster.length > 0 ? (
                <>
                  <p>{roster.length} élève{roster.length === 1 ? '' : 's'} actif{roster.length === 1 ? '' : 's'}.</p>
                  <ol className="teacher-portal__roster-list">
                    {roster.map((student) => (
                      <li key={student.id}>
                        <span>{student.last_name} {student.first_name}</span>
                        <span>{student.registration_number ?? 'Matricule non renseigné'}</span>
                      </li>
                    ))}
                  </ol>
                </>
              ) : null}
            </section>
          ) : null}
          {assessmentAssignment ? (
            <div id="teacher-assessments-panel">
              <TeacherAssessmentPanel
                key={assessmentAssignmentKey}
                assignment={assessmentAssignment}
                onClose={() => setAssessmentAssignment(null)}
              />
            </div>
          ) : null}
        </>
      ) : null}
    </section>
  )
}
