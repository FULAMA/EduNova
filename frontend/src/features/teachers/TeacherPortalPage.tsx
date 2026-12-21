import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { ApiError } from '../../shared/api/client'
import { useSchoolBranding } from '../setup/school-branding'
import {
  getMyAssignedClassStudents,
  getMyTeacherAssignments,
  getMyGradeEntryPeriods,
  getMyGradebook,
  saveTeacherSubjectAverage,
  type TeacherAssignment,
  type TeacherRosterStudent,
  type TeacherGradePeriod,
  type TeacherGradebook,
} from './teacher-portal.service'
import TeacherAttendancePanel from './TeacherAttendancePanel'
import PublishedAnnouncements from '../communications/PublishedAnnouncements'

import './TeacherPortalPage.css'

function getAssignmentKey(assignment: TeacherAssignment): string {
  return `${assignment.academic_year_id}-${assignment.academic_class_id}-${assignment.subject_id}`
}

export default function TeacherPortalPage() {
  const { branding } = useSchoolBranding()
  const [assignments, setAssignments] = useState<TeacherAssignment[]>([])
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading')
  const [errorMessage, setErrorMessage] = useState('')
  const [selectedAssignment, setSelectedAssignment] = useState<TeacherAssignment | null>(null)
  const [roster, setRoster] = useState<TeacherRosterStudent[]>([])
  const [rosterStatus, setRosterStatus] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const [gradeAssignment, setGradeAssignment] = useState<TeacherAssignment | null>(null)
  const [gradePeriods, setGradePeriods] = useState<TeacherGradePeriod[]>([])
  const [gradePeriodId, setGradePeriodId] = useState('')
  const [gradebook, setGradebook] = useState<TeacherGradebook | null>(null)
  const [gradeStatus, setGradeStatus] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const [gradeError, setGradeError] = useState('')
  const [gradeInputs, setGradeInputs] = useState<Record<string, string>>({})
  const [savingStudentId, setSavingStudentId] = useState<string | null>(null)
  const [savingAll, setSavingAll] = useState(false)
  const [gradeNotice, setGradeNotice] = useState('')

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
  const gradeAssignmentKey = gradeAssignment ? getAssignmentKey(gradeAssignment) : null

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

  async function loadGradebook(assignment: TeacherAssignment, periodId: string) {
    setGradePeriodId(periodId)
    setGradebook(null)
    setGradeStatus('loading')
    setGradeError('')
    setGradeNotice('')
    try {
      const result = await getMyGradebook(assignment, periodId)
      setGradebook(result)
      setGradeInputs(Object.fromEntries(
        result.students.map((student) => [
          student.student_id,
          student.average === null ? '' : String(student.average),
        ]),
      ))
      setGradeStatus('ready')
    } catch (reason) {
      setGradeStatus('error')
      setGradeError(reason instanceof ApiError ? reason.message : 'Impossible de charger le carnet de notes.')
    }
  }

  async function openGradebook(assignment: TeacherAssignment) {
    setGradeAssignment(assignment)
    setGradebook(null)
    setGradePeriods([])
    setGradePeriodId('')
    setGradeInputs({})
    setGradeStatus('loading')
    setGradeError('')
    setGradeNotice('')
    try {
      const periods = await getMyGradeEntryPeriods(assignment)
      setGradePeriods(periods)
      if (periods.length === 0) {
        setGradeStatus('ready')
        return
      }
      await loadGradebook(assignment, periods[0].id)
    } catch (reason) {
      setGradeStatus('error')
      setGradeError(reason instanceof ApiError ? reason.message : 'Impossible de charger les périodes de saisie.')
    }
  }

  async function saveAverage(studentId: string, gradingScale: number | null) {
    if (!gradeAssignment || !gradePeriodId) return
    const rawValue = gradeInputs[studentId]?.trim() ?? ''
    const value = Number(rawValue)
    const maximum = gradingScale ?? 20
    if (!rawValue || !Number.isFinite(value) || value < 0 || value > maximum) {
      setGradeNotice(`Saisissez une moyenne comprise entre 0 et ${maximum}.`)
      return
    }
    setSavingStudentId(studentId)
    setGradeNotice('')
    try {
      await saveTeacherSubjectAverage(
        studentId, gradePeriodId, gradeAssignment.subject_id, value,
      )
      const refreshed = await getMyGradebook(gradeAssignment, gradePeriodId)
      setGradebook(refreshed)
      setGradeInputs(Object.fromEntries(
        refreshed.students.map((student) => [
          student.student_id,
          student.average === null ? '' : String(student.average),
        ]),
      ))
      setGradeNotice('Moyenne enregistrée. Le dossier conserve sa politique académique d’origine.')
    } catch (reason) {
      setGradeNotice(reason instanceof ApiError ? reason.message : 'La moyenne n’a pas pu être enregistrée.')
    } finally {
      setSavingStudentId(null)
    }
  }

  async function saveAllAverages() {
    if (!gradeAssignment || !gradePeriodId || !gradebook || savingAll || savingStudentId) return

    const pending = gradebook.students
      .filter((student) => student.can_enter)
      .map((student) => ({
        student,
        raw: gradeInputs[student.student_id]?.trim() ?? '',
      }))
      .filter((item) => item.raw !== '')

    if (pending.length === 0) {
      setGradeNotice('Aucune note saisie à enregistrer.')
      return
    }

    const invalid = pending.filter(({ student, raw }) => {
      const value = Number(raw)
      const maximum = student.grading_scale ?? 20
      return !Number.isFinite(value) || value < 0 || value > maximum
    })
    if (invalid.length > 0) {
      setGradeNotice(`Corrigez les notes hors barème : ${invalid.map(({ student }) => `${student.last_name} ${student.first_name}`).join(', ')}.`)
      return
    }

    setSavingAll(true)
    setGradeNotice(`Enregistrement de ${pending.length} note(s)…`)
    let saved = 0
    let failedStudent = ''
    let failureMessage = ''
    try {
      for (const { student, raw } of pending) {
        try {
          await saveTeacherSubjectAverage(
            student.student_id,
            gradePeriodId,
            gradeAssignment.subject_id,
            Number(raw),
          )
          saved += 1
        } catch (reason) {
          failedStudent = `${student.last_name} ${student.first_name}`
          failureMessage = reason instanceof ApiError
            ? reason.message
            : 'Erreur réseau ou serveur.'
          break
        }
      }

      const refreshed = await getMyGradebook(gradeAssignment, gradePeriodId)
      setGradebook(refreshed)
      setGradeInputs(Object.fromEntries(
        refreshed.students.map((student) => [
          student.student_id,
          student.average === null
            ? (gradeInputs[student.student_id] ?? '')
            : String(student.average),
        ]),
      ))
      if (failedStudent) {
        setGradeNotice(`${saved} note(s) enregistrée(s). Arrêt sur ${failedStudent} : ${failureMessage}. Les autres notes restent à vérifier.`)
      } else {
        setGradeNotice(`${saved} note(s) enregistrée(s). Les dossiers conservent leur politique académique d’origine.`)
      }
    } catch (reason) {
      setGradeNotice(`${saved} note(s) enregistrée(s), mais le carnet n’a pas pu être actualisé. Rechargez-le avant toute nouvelle saisie. ${reason instanceof ApiError ? reason.message : ''}`)
    } finally {
      setSavingAll(false)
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
                  <button
                    type="button"
                    aria-expanded={gradeAssignmentKey === getAssignmentKey(assignment)}
                    aria-controls={gradeAssignmentKey === getAssignmentKey(assignment) ? 'teacher-gradebook-panel' : undefined}
                    aria-label={`Ouvrir le carnet de notes de ${assignment.subject_label ?? 'la matière'}, classe ${assignment.academic_class_label ?? 'inconnue'}`}
                    onClick={() => {
                      if (gradeAssignmentKey === getAssignmentKey(assignment)) {
                        setGradeAssignment(null)
                        setGradeStatus('idle')
                      } else {
                        void openGradebook(assignment)
                      }
                    }}
                  >
                    {gradeAssignmentKey === getAssignmentKey(assignment) ? 'Fermer le carnet' : 'Carnet de notes'}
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
          {gradeAssignment ? (
            <section
              className="teacher-portal__gradebook"
              id="teacher-gradebook-panel"
              aria-labelledby="teacher-gradebook-title"
              aria-busy={gradeStatus === 'loading' || savingAll || savingStudentId !== null}
            >
              <div>
                <p className="teacher-portal__eyebrow">Saisie pédagogique</p>
                <h2 id="teacher-gradebook-title">
                  {gradeAssignment.subject_label ?? 'Matière'} · {gradeAssignment.academic_class_label ?? 'Classe'}
                </h2>
                <p>Une moyenne par élève et par période. Les dossiers doivent être initialisés par l’administration avant la saisie.</p>
              </div>
              {gradeStatus === 'loading' ? <p role="status" aria-live="polite" aria-busy="true">Chargement du carnet de notes…</p> : null}
              {gradeStatus === 'error' ? (
                <div role="alert">
                  <p>{gradeError}</p>
                  <button type="button" onClick={() => void openGradebook(gradeAssignment)}>Recharger le carnet</button>
                </div>
              ) : null}
              {gradeStatus === 'ready' && gradePeriods.length === 0 ? (
                <p role="status">Aucune période active n’est disponible pour cette année scolaire.</p>
              ) : null}
              {gradePeriods.length > 0 ? (
                <label className="teacher-portal__period">
                  Période académique
                  <select
                    value={gradePeriodId}
                    onChange={(event) => {
                      if (gradeAssignment) void loadGradebook(gradeAssignment, event.target.value)
                    }}
                  >
                    {gradePeriods.map((period) => (
                      <option key={period.id} value={period.id}>{period.name}</option>
                    ))}
                  </select>
                </label>
              ) : null}
              {gradeStatus === 'ready' && gradebook ? (
                <>
                  <p>{gradebook.students.length} élève{gradebook.students.length === 1 ? '' : 's'} dans le carnet · {gradebook.period_name}</p>
                  {gradebook.students.some((student) => student.can_enter) ? (
                    <div className="teacher-portal__bulk-actions">
                      <p id="teacher-bulk-save-help">Saisissez au moins une moyenne. Les lignes laissées vides seront ignorées. En cas d’erreur, les enregistrements déjà confirmés sont conservés.</p>
                      <button
                        type="button"
                        disabled={savingAll || savingStudentId !== null || !gradebook.students.some((student) => student.can_enter && (gradeInputs[student.student_id]?.trim() ?? '') !== '')}
                        aria-describedby="teacher-bulk-save-help"
                        onClick={() => void saveAllAverages()}
                      >
                        {savingAll ? 'Enregistrement en cours…' : 'Enregistrer toutes les notes saisies'}
                      </button>
                    </div>
                  ) : null}
                  {gradebook.students.length === 0 ? (
                    <p role="status">Aucun élève actif n’est affecté à cette classe pour cette année.</p>
                  ) : (
                    <div className="teacher-portal__grade-rows">
                      {gradebook.students.map((student) => (
                        <article className="teacher-portal__grade-row" key={student.student_id}>
                          <div className="teacher-portal__student">
                            <strong>{student.last_name} {student.first_name}</strong>
                            <span>{student.registration_number ?? 'Matricule non renseigné'}</span>
                          </div>
                          {student.entry_status === 'RECORDED' ? (
                            <p className="teacher-portal__grade-state" role="status">
                              Moyenne enregistrée : <strong>{student.average} / {student.grading_scale}</strong>
                            </p>
                          ) : null}
                          {student.can_enter ? (
                            <div className="teacher-portal__grade-entry">
                              <label htmlFor={`grade-${student.student_id}`}>
                                Moyenne / {student.grading_scale ?? 20}
                              </label>
                              <input
                                id={`grade-${student.student_id}`}
                                type="number"
                                min="0"
                                max={student.grading_scale ?? 20}
                                step="0.01"
                                inputMode="decimal"
                                aria-label={`Moyenne de ${student.last_name} ${student.first_name} sur ${student.grading_scale ?? 20}`}
                                value={gradeInputs[student.student_id] ?? ''}
                                onChange={(event) => setGradeInputs((current) => ({
                                  ...current,
                                  [student.student_id]: event.target.value,
                                }))}
                              />
                              <button
                                type="button"
                                disabled={savingStudentId !== null || savingAll}
                                aria-label={`Enregistrer la moyenne de ${student.last_name} ${student.first_name}`}
                                onClick={() => void saveAverage(student.student_id, student.grading_scale)}
                              >
                                {savingStudentId === student.student_id ? 'Enregistrement…' : 'Enregistrer'}
                              </button>
                            </div>
                          ) : null}
                          {student.entry_status === 'MISSING_RECORD' ? (
                            <p className="teacher-portal__grade-state">Dossier académique à initialiser par l’administration.</p>
                          ) : null}
                          {student.entry_status === 'COMPETENCY_MODE' ? (
                            <p className="teacher-portal__grade-state">Évaluation par compétences : la saisie numérique est désactivée.</p>
                          ) : null}
                          {student.entry_status === 'LOCKED' ? (
                            <p className="teacher-portal__grade-state">Dossier verrouillé. Contactez la direction pour toute correction.</p>
                          ) : null}
                        </article>
                      ))}
                    </div>
                  )}
                </>
              ) : null}
              {gradeNotice ? <p role="status" aria-live="polite">{gradeNotice}</p> : null}
            </section>
          ) : null}
        </>
      ) : null}
    </section>
  )
}
