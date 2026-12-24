import { Icon } from '../../shared/components/Icon'
import { useEffect, useRef, useState } from 'react'

import { ApiError } from '../../shared/api/client'
import { listAcademicClasses, listAcademicOptions, listClassOptions, type AcademicClass } from '../classes/classes.service'
import { listStudents } from '../students/services/student.service'
import { AnnualPromotionPanel } from './AnnualPromotionPanel'
import type { Student } from '../students/types/student.types'
import {
  activateAcademicYear,
  changeStudentAssignmentStatus,
  createAcademicYear,
  createEnrollment,
  createStudentAssignment,
  listAcademicYears,
  listStudentAssignments,
  listStudentEnrollments,
  transferEnrollment,
  type AcademicYear,
  type StudentAssignment,
  type Enrollment,
} from './enrollment.service'
import ContextualHelp from '../guide/ContextualHelp'
import './EnrollmentsPage.css'

function errorText(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 401) return 'Votre session a expire. Reconnectez-vous.'
    if (error.status === 403) return 'Votre compte ne peut pas gerer les inscriptions.'
    if (error.status === 409) {
      return error.message || 'Cette operation entre en conflit avec une regle existante.'
    }
    if (error.status === 400) {
      return error.message || 'La requete est invalide.'
    }
  }
  return 'Les donnees d inscription ne peuvent pas etre chargees.'
}

export default function EnrollmentsPage() {
  const [years, setYears] = useState<AcademicYear[]>([])
  const [students, setStudents] = useState<Student[]>([])
  const [classes, setClasses] = useState<AcademicClass[]>([])
  const [assignments, setAssignments] = useState<StudentAssignment[]>([])
  const [enrollments, setEnrollments] = useState<Enrollment[]>([])
  const [enrollmentsStatus, setEnrollmentsStatus] = useState<'loading' | 'loaded' | 'error'>('loading')
  const [enrollmentsError, setEnrollmentsError] = useState('')
  const [transferMode, setTransferMode] = useState<'internal' | 'external'>('internal')
  const [transferTargetClassId, setTransferTargetClassId] = useState('')
  const [transferOptions, setTransferOptions] = useState<Array<{ id: string; name: string }>>([])
  const [transferOptionsLoading, setTransferOptionsLoading] = useState(false)
  const [transferOptionId, setTransferOptionId] = useState('')
  const [externalDestination, setExternalDestination] = useState('')
  const [transferDate, setTransferDate] = useState('')
  const [transferReason, setTransferReason] = useState('')
  const [transferSubmitting, setTransferSubmitting] = useState(false)
  const [assignmentsStudentId, setAssignmentsStudentId] = useState('')
  const [assignmentsStatusStudentId, setAssignmentsStatusStudentId] = useState('')
  const [studentId, setStudentId] = useState('')
  const [yearId, setYearId] = useState('')
  const [classId, setClassId] = useState('')
  const [admissionYearId, setAdmissionYearId] = useState('')
  const [admissionClassId, setAdmissionClassId] = useState('')
  const [admissionOptionId, setAdmissionOptionId] = useState('')
  const [admissionOptions, setAdmissionOptions] = useState<Array<{ id: string; name: string }>>([])
  const [admissionOptionsLoading, setAdmissionOptionsLoading] = useState(false)
  const [admissionDate, setAdmissionDate] = useState('')
  const [admissionPreviousEstablishment, setAdmissionPreviousEstablishment] = useState('')
  const [admissionPreviousClass, setAdmissionPreviousClass] = useState('')
  const [admissionReason, setAdmissionReason] = useState('')
  const [admissionSubmitting, setAdmissionSubmitting] = useState(false)
  const [label, setLabel] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [loading, setLoading] = useState(true)
  const [resourcesFailed, setResourcesFailed] = useState(false)
  const [assignmentsStatus, setAssignmentsStatus] = useState<'loading' | 'loaded' | 'error'>('loading')
  const [assignmentsError, setAssignmentsError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [actionInProgressId, setActionInProgressId] = useState<string | null>(null)
  const [yearActionInProgressId, setYearActionInProgressId] = useState<string | null>(null)
  const assignmentsRequestId = useRef(0)
  const enrollmentsRequestId = useRef(0)

  const load = async () => {
    setLoading(true)
    setError('')
    setSuccess('')
    try {
      const [loadedYears, loadedStudents, loadedClasses] = await Promise.all([
        listAcademicYears(),
        listStudents(),
        listAcademicClasses(),
      ])
      setYears(loadedYears)
      setStudents(loadedStudents)
      setClasses(loadedClasses)
      setResourcesFailed(false)
      setStudentId((current) => current || loadedStudents.find((student) => student.status === 'active')?.id || loadedStudents[0]?.id || '')
      setYearId((current) => current || loadedYears.find((year) => year.status === 'ACTIVE')?.id || loadedYears[0]?.id || '')
      setClassId((current) => current || loadedClasses.find((item) => item.active)?.id || '')
      setAdmissionYearId((current) => current || loadedYears.find((year) => year.status === 'ACTIVE')?.id || '')
      setAdmissionClassId((current) => current || loadedClasses.find((item) => item.active)?.id || '')
    } catch (reason) {
      setResourcesFailed(true)
      setError(errorText(reason))
    } finally {
      setLoading(false)
    }
  }

  const loadEnrollments = async (selectedStudentId: string) => {
    const requestId = ++enrollmentsRequestId.current
    if (!selectedStudentId) {
      setEnrollments([])
      setEnrollmentsStatus('loaded')
      return
    }
    setEnrollments([])
    setEnrollmentsStatus('loading')
    setEnrollmentsError('')
    try {
      const loaded = await listStudentEnrollments(selectedStudentId)
      if (requestId !== enrollmentsRequestId.current) return
      setEnrollments(loaded)
      setEnrollmentsStatus('loaded')
    } catch (reason) {
      if (requestId !== enrollmentsRequestId.current) return
      setEnrollmentsStatus('error')
      setEnrollmentsError(errorText(reason))
    }
  }

  const loadAssignments = async (selectedStudentId: string) => {
    const requestId = ++assignmentsRequestId.current
    setAssignmentsStatusStudentId(selectedStudentId)
    setAssignmentsStatus('loading')
    setAssignmentsError('')
    if (!selectedStudentId) {
      setAssignments([])
      setAssignmentsStudentId('')
      setAssignmentsStatus('loaded')
      return
    }
    try {
      const loadedAssignments = await listStudentAssignments(selectedStudentId)
      if (requestId !== assignmentsRequestId.current) return
      setAssignments(loadedAssignments)
      setAssignmentsStudentId(selectedStudentId)
      setAssignmentsStatus('loaded')
    } catch (reason) {
      if (requestId !== assignmentsRequestId.current) return
      setAssignmentsStatus('error')
      setAssignmentsError(errorText(reason))
    }
  }

  useEffect(() => {
    queueMicrotask(() => void load())
  }, [])

  useEffect(() => {
    queueMicrotask(() => void loadAssignments(studentId))
    queueMicrotask(() => void loadEnrollments(studentId))
  }, [studentId])


  useEffect(() => {
    if (transferMode !== 'internal' || !transferTargetClassId) return
    let current = true
    Promise.all([listClassOptions(transferTargetClassId), listAcademicOptions()])
      .then(([links, options]) => {
        if (!current) return
        const byId = new Map(options.map((option) => [option.id, option.name]))
        setTransferOptions(links.filter((link) => link.active).map((link) => ({
          id: link.academic_option_id,
          name: byId.get(link.academic_option_id) ?? 'Option non libellée',
        })))
      })
      .catch(() => {
        if (current) setTransferOptions([])
      })
      .finally(() => { if (current) setTransferOptionsLoading(false) })
    return () => { current = false }
  }, [transferMode, transferTargetClassId])

  useEffect(() => {
    if (!admissionClassId) return
    let current = true
    Promise.all([listClassOptions(admissionClassId), listAcademicOptions()])
      .then(([links, options]) => {
        if (!current) return
        const byId = new Map(options.filter((option) => option.active).map((option) => [option.id, option.name]))
        setAdmissionOptions(links.filter((link) => link.active && byId.has(link.academic_option_id)).map((link) => ({
          id: link.academic_option_id,
          name: byId.get(link.academic_option_id) ?? 'Option',
        })))
        setAdmissionOptionId('')
      })
      .catch(() => { if (current) setAdmissionOptions([]) })
      .finally(() => { if (current) setAdmissionOptionsLoading(false) })
    return () => { current = false }
  }, [admissionClassId])

  const submitAdmission = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (admissionSubmitting || !studentId || !admissionYearId || !admissionClassId) return
    setAdmissionSubmitting(true)
    setError('')
    setSuccess('')
    try {
      await createEnrollment({
        student_id: studentId,
        academic_year_id: admissionYearId,
        academic_class_id: admissionClassId,
        academic_option_id: admissionOptionId || undefined,
        enrollment_date: admissionDate || undefined,
        previous_establishment: admissionPreviousEstablishment.trim() || undefined,
        previous_class: admissionPreviousClass.trim() || undefined,
        transfer_reason: admissionReason.trim() || undefined,
      })
      await Promise.all([loadEnrollments(studentId), loadAssignments(studentId)])
      setAdmissionDate('')
      setAdmissionPreviousEstablishment('')
      setAdmissionPreviousClass('')
      setAdmissionReason('')
      setSuccess('Admission enregistrée. L’inscription et l’affectation active ont été créées ensemble.')
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setAdmissionSubmitting(false)
    }
  }


  const submitYear = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setSubmitting(true)
    setError('')
    try {
      await createAcademicYear({ label, start_date: startDate, end_date: endDate })
      setLabel('')
      setStartDate('')
      setEndDate('')
      await load()
      setSuccess('Année scolaire créée. Elle doit être activée avant toute affectation active.')
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setSubmitting(false)
    }
  }

  const submitAssignment = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setSubmitting(true)
    setError('')
    setSuccess('')
    try {
      await createStudentAssignment({
        student_id: studentId,
        academic_year_id: yearId,
        academic_class_id: classId,
      })
      await loadAssignments(studentId)
      setSuccess('Affectation préparée. Elle reste en brouillon jusqu’à son activation explicite.')
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setSubmitting(false)
    }
  }

  const submitTransfer = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const activeEnrollment = enrollments.find((item) => item.status === 'ACTIVE')
    if (!activeEnrollment || transferSubmitting) return
    setTransferSubmitting(true)
    setError('')
    setSuccess('')
    try {
      await transferEnrollment(activeEnrollment.id, transferMode === 'internal'
        ? { new_class_id: transferTargetClassId, new_option_id: transferOptionId || undefined, transfer_date: transferDate || undefined, reason: transferReason.trim() || undefined }
        : { external_destination: externalDestination.trim(), transfer_date: transferDate || undefined, reason: transferReason.trim() || undefined })
      await Promise.all([loadEnrollments(studentId), loadAssignments(studentId)])
      setExternalDestination('')
      setTransferReason('')
      setSuccess(transferMode === 'internal'
        ? 'Transfert interne enregistré. L’ancienne affectation est clôturée et la nouvelle est active.'
        : 'Sortie vers un autre établissement enregistrée. L’affectation opérationnelle a été clôturée.')
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setTransferSubmitting(false)
    }
  }

  const handleAssignmentStatusChange = async (assignmentId: string, action: 'activate' | 'cancel' | 'close') => {
    if (actionInProgressId) return
    setActionInProgressId(assignmentId)
    setError('')
    setSuccess('')
    try {
      await changeStudentAssignmentStatus(assignmentId, action)
      await loadAssignments(studentId)
      setSuccess(action === 'activate'
        ? 'Affectation activée avec succès.'
        : action === 'close'
          ? 'Affectation clôturée et conservée dans l’historique.'
          : 'Affectation annulée.')
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setActionInProgressId(null)
    }
  }

  const handleYearActivation = async (yearId: string) => {
    if (yearActionInProgressId) return
    setYearActionInProgressId(yearId)
    setError('')
    setSuccess('')
    try {
      await activateAcademicYear(yearId)
      await load()
      setSuccess('Année scolaire activée.')
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setYearActionInProgressId(null)
    }
  }


  const visibleAssignments = assignmentsStudentId === studentId ? assignments : []
  const visibleAssignmentsStatus = assignmentsStatusStudentId === studentId
    ? assignmentsStatus
    : studentId ? 'loading' : 'loaded'

  return (
    <main className="enrollments-page">
      <header className="enrollments-page__header">
        <p>Etablissement</p>
        <h1>Annees et inscriptions</h1>
        <p>Pour une première admission, utilisez le formulaire dédié : l’inscription et l’affectation sont créées ensemble.</p>
      </header>
      <ContextualHelp
        title="Comment gérer le parcours administratif d’un élève ?"
        summary="Respectez cet ordre pour éviter les inscriptions incohérentes et conserver un historique fiable."
        steps={[
          'Créez l’année scolaire avec ses dates, puis activez-la après vérification.',
          'Sélectionnez le dossier de l’élève, l’année active et une classe active pour enregistrer son admission.',
          'Consultez l’historique pour vérifier qu’une inscription active existe déjà avant toute nouvelle opération.',
          'Pour un changement de classe, choisissez un transfert interne ; pour une sortie, indiquez l’établissement de destination.',
          'Le passage de classe exige une délibération annuelle validée avec une décision « admis ».'
        ]}
        warning="Une admission crée ensemble l’inscription et l’affectation active. Un transfert clôture l’affectation précédente. Vérifiez l’élève et la destination avant de confirmer."
      />
      {loading ? <p role="status" aria-busy="true">Chargement...</p> : null}
      {error ? <p role="alert">{error}</p> : null}
      {success ? <p role="status">{success}</p> : null}

      <section className="enrollments-page__section" aria-labelledby="academic-year-title">
        <h2 id="academic-year-title">Creer une annee scolaire</h2>
        <p className="enrollments-page__help-text">Exemple : 2026-2027. La création place l’année en brouillon ; utilisez ensuite « Activer » après contrôle des dates. Une année active est nécessaire pour les admissions.</p>
        <form className="enrollments-page__form" onSubmit={submitYear}>
          <label>Libelle<input required value={label} onChange={(event) => setLabel(event.target.value)} placeholder="2026-2027" /></label>
          <label>Debut<input required type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} /></label>
          <label>Fin<input required type="date" value={endDate} onChange={(event) => setEndDate(event.target.value)} /></label>
          <button className="enrollments-page__primary-action" type="submit" disabled={submitting}>Creer</button>
        </form>
        <ul className="enrollments-page__list enrollments-page__year-list">
          {years.map((year) => (
            <li key={year.id}>
              {year.label} - {year.status}
              {year.status === 'DRAFT' ? (
                <button
                  className="enrollments-page__list-action"
                  type="button"
                  disabled={yearActionInProgressId !== null}
                  onClick={() => void handleYearActivation(year.id)}
                >
                  {yearActionInProgressId === year.id ? 'Activation...' : 'Activer'}
                </button>
              ) : null}
            </li>
          ))}
        </ul>
        {!loading && !resourcesFailed && years.length === 0 ? (
          <p role="status">Aucune année scolaire n’est configurée. Créez-en une avec le formulaire ci-dessus.</p>
        ) : null}
      </section>

      <section className="enrollments-page__section" aria-labelledby="admission-title">
        <h2 id="admission-title">Admission / réinscription</h2>
        <p>L’admission crée simultanément l’inscription administrative et l’affectation opérationnelle active. Vérifiez d’abord que le dossier de l’élève existe et qu’il ne s’agit pas d’un doublon.</p>
        <p className="enrollments-page__help-text">Choisissez uniquement une année active et une classe active. Les informations sur l’établissement et la classe précédents servent à documenter la provenance ; elles ne remplacent pas le contrôle du dossier.</p>
        <form className="enrollments-page__form" onSubmit={(event) => void submitAdmission(event)}>
          <label>Élève
            <select required value={studentId} onChange={(event) => setStudentId(event.target.value)}>
              {students.map((student) => <option key={student.id} value={student.id}>{student.firstName} {student.lastName}</option>)}
            </select>
          </label>
          <label>Année scolaire active
            <select required value={admissionYearId} onChange={(event) => setAdmissionYearId(event.target.value)}>
              <option value="">Sélectionner une année active</option>
              {years.filter((year) => year.status === 'ACTIVE').map((year) => <option key={year.id} value={year.id}>{year.label}</option>)}
            </select>
          </label>
          <label>Classe
            <select required value={admissionClassId} onChange={(event) => { setAdmissionClassId(event.target.value); setAdmissionOptionId(''); setAdmissionOptions([]); setAdmissionOptionsLoading(Boolean(event.target.value)) }}>
              <option value="">Sélectionner une classe</option>
              {classes.filter((academicClass) => academicClass.active).map((academicClass) => <option key={academicClass.id} value={academicClass.id}>{academicClass.name}</option>)}
            </select>
          </label>
          {admissionOptionsLoading ? <p role="status">Chargement des options…</p> : null}
          {admissionOptions.length > 0 ? (
            <label>Option / filière
              <select value={admissionOptionId} onChange={(event) => setAdmissionOptionId(event.target.value)}>
                <option value="">Aucune option</option>
                {admissionOptions.map((option) => <option key={option.id} value={option.id}>{option.name}</option>)}
              </select>
            </label>
          ) : null}
          <label>Date d’admission (facultative)<input type="date" value={admissionDate} onChange={(event) => setAdmissionDate(event.target.value)} /></label>
          <label>Établissement précédent (facultatif)<input maxLength={200} value={admissionPreviousEstablishment} onChange={(event) => setAdmissionPreviousEstablishment(event.target.value)} /></label>
          <label>Classe précédente (facultatif)<input maxLength={120} value={admissionPreviousClass} onChange={(event) => setAdmissionPreviousClass(event.target.value)} /></label>
          <label>Motif / provenance (facultatif)<input maxLength={500} value={admissionReason} onChange={(event) => setAdmissionReason(event.target.value)} /></label>
          {!years.some((year) => year.status === 'ACTIVE') ? <p role="status">Aucune année scolaire active. Activez une année avant d’admettre un élève.</p> : null}
          <button className="enrollments-page__primary-action" type="submit" disabled={admissionSubmitting || loading || !studentId || !admissionYearId || !admissionClassId}>
            {admissionSubmitting ? 'Admission en cours…' : 'Enregistrer l’admission'}
          </button>
        </form>
      </section>

      <section className="enrollments-page__section" aria-labelledby="enrollment-history-title">
        <h2 id="enrollment-history-title">Historique des inscriptions et transferts</h2>
        {enrollmentsStatus === 'loading' ? <p role="status" aria-busy="true">Chargement de l’historique…</p> : null}
        {enrollmentsStatus === 'error' ? <div role="alert"><p>{enrollmentsError}</p><button type="button" onClick={() => void loadEnrollments(studentId)}>Réessayer</button></div> : null}
        {enrollmentsStatus === 'loaded' && enrollments.length === 0 ? <p role="status">Aucune inscription historique pour cet élève.</p> : null}
        <ul className="enrollments-page__list">
          {enrollments.map((enrollment) => (
            <li key={enrollment.id}>
              <span>{years.find((year) => year.id === enrollment.academic_year_id)?.label ?? 'Année inconnue'} · {classes.find((item) => item.id === enrollment.academic_class_id)?.name ?? 'Classe inconnue'} · {enrollment.status} · {enrollment.enrollment_date}{enrollment.end_date ? <><Icon name="arrow-right" size={14} /> {enrollment.end_date}</> : ''}</span>
              {enrollment.transfer_reason ? <small>Motif : {enrollment.transfer_reason}</small> : null}
            </li>
          ))}
        </ul>
        {enrollments.some((item) => item.status === 'ACTIVE') ? (
          <form className="enrollments-page__form" onSubmit={(event) => void submitTransfer(event)}>
            <h3>Transférer l’élève</h3>
            <label>Type de transfert<select value={transferMode} onChange={(event) => { const mode = event.target.value as 'internal' | 'external'; setTransferMode(mode); if (mode === 'internal' && transferTargetClassId) setTransferOptionsLoading(true) }}><option value="internal">Vers une autre classe de l’établissement</option><option value="external">Vers un autre établissement</option></select></label>
            {transferMode === 'internal' ? (
              <>
              <label>Classe de destination<select required value={transferTargetClassId} onChange={(event) => { setTransferTargetClassId(event.target.value); setTransferOptionId(''); setTransferOptions([]); setTransferOptionsLoading(Boolean(event.target.value)) }}><option value="">Sélectionner une classe</option>{classes.filter((item) => item.active && item.id !== enrollments.find((row) => row.status === 'ACTIVE')?.academic_class_id).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
              {transferOptionsLoading ? <p role="status">Chargement des options de la classe…</p> : null}
              {transferOptions.length > 0 ? (
                <label>Option / filière de destination<select value={transferOptionId} onChange={(event) => setTransferOptionId(event.target.value)}><option value="">Conserver l’option actuelle si compatible</option>{transferOptions.map((option) => <option key={option.id} value={option.id}>{option.name}</option>)}</select></label>
              ) : null}
              </>
            ) : (
              <label>Établissement de destination<input required maxLength={200} value={externalDestination} onChange={(event) => setExternalDestination(event.target.value)} /></label>
            )}
            <p className="enrollments-page__help-text">{transferMode === 'internal' ? 'Un transfert interne ferme l’affectation actuelle et active la nouvelle classe dans le même établissement.' : 'Un transfert externe enregistre la sortie vers un autre établissement et clôture l’affectation opérationnelle.'}</p>
            <label>Date effective (facultative)<input type="date" value={transferDate} onChange={(event) => setTransferDate(event.target.value)} /></label>
            <label>Motif (facultatif)<input maxLength={500} value={transferReason} onChange={(event) => setTransferReason(event.target.value)} /></label>
            <button className="enrollments-page__primary-action" type="submit" disabled={transferSubmitting || (transferMode === 'internal' ? !transferTargetClassId : !externalDestination.trim())}>{transferSubmitting ? 'Transfert en cours…' : 'Confirmer le transfert'}</button>
          </form>
        ) : null}
      </section>

      <section className="enrollments-page__section" aria-labelledby="assignment-title">
        <h2 id="assignment-title">Preparer une affectation</h2>
        <p className="enrollments-page__help-text">Une affectation ne peut devenir active que si une inscription active du même élève existe déjà dans la même année et la même classe. Pour inscrire un élève, utilisez « Admission / réinscription ».</p>
        {!loading && !resourcesFailed && students.length === 0 ? (
          <p role="status">Aucun élève n’est disponible pour préparer une affectation.</p>
        ) : null}
        {!loading && !resourcesFailed && classes.length === 0 ? (
          <p role="status">Aucune classe n’est disponible pour préparer une affectation.</p>
        ) : null}
        <form className="enrollments-page__form" onSubmit={submitAssignment}>
          <label>Eleve<select required value={studentId} onChange={(event) => setStudentId(event.target.value)}>{students.map((student) => <option key={student.id} value={student.id}>{student.firstName} {student.lastName}</option>)}</select></label>
          <label>Annee<select required value={yearId} onChange={(event) => setYearId(event.target.value)}>{years.map((year) => <option key={year.id} value={year.id}>{year.label} ({year.status})</option>)}</select></label>
          <label>Classe<select required value={classId} onChange={(event) => setClassId(event.target.value)}>{classes.map((academicClass) => <option key={academicClass.id} value={academicClass.id}>{academicClass.name}</option>)}</select></label>
          <button className="enrollments-page__primary-action" type="submit" disabled={submitting || !studentId || !yearId || !classId}>Creer le brouillon</button>
        </form>
        {visibleAssignmentsStatus === 'loading' && studentId ? (
          <p role="status" aria-busy="true">Chargement des affectations de cet élève…</p>
        ) : null}
        {visibleAssignmentsStatus === 'error' ? (
          <div role="alert">
            <p>{assignmentsError}</p>
            <button type="button" onClick={() => void loadAssignments(studentId)}>Réessayer</button>
          </div>
        ) : null}
        {visibleAssignmentsStatus === 'loaded' && studentId && visibleAssignments.length === 0 ? (
          <p role="status">Aucune affectation n’est enregistrée pour cet élève.</p>
        ) : null}
        <ul className="enrollments-page__list enrollments-page__assignment-list">
          {visibleAssignments.map((assignment) => {
            const isProcessing = actionInProgressId === assignment.id
            return (
              <li key={assignment.id}>
                <span>Affectation {assignment.id}: {assignment.status}</span>
                {assignment.status === 'DRAFT' ? (
                  <>
                    <button
                      className="enrollments-page__list-action"
                      type="button"
                      disabled={actionInProgressId !== null}
                      onClick={() => void handleAssignmentStatusChange(assignment.id, 'activate')}
                    >
                      {isProcessing ? 'Activation...' : 'Activer'}
                    </button>
                    <button
                      className="enrollments-page__list-action enrollments-page__list-action--danger"
                      type="button"
                      disabled={actionInProgressId !== null}
                      onClick={() => void handleAssignmentStatusChange(assignment.id, 'cancel')}
                    >
                      {isProcessing ? 'Annulation...' : 'Annuler'}
                    </button>
                  </>
                ) : null}
                {assignment.status === 'ACTIVE' ? (
                  <button
                    className="enrollments-page__list-action"
                    type="button"
                    disabled={actionInProgressId !== null}
                    onClick={() => void handleAssignmentStatusChange(assignment.id, 'close')}
                  >
                    {isProcessing ? 'Cloture...' : 'Cloturer'}
                  </button>
                ) : null}
              </li>
            )
          })}
        </ul>
        {visibleAssignments.some((assignment) => assignment.status === 'ACTIVE') ? (
          <AnnualPromotionPanel
            studentId={studentId}
            assignments={visibleAssignments}
            years={years}
            classes={classes}
            onPromoted={async () => {
              await loadAssignments(studentId)
              setSuccess('Passage de classe enregistré. L’affectation précédente reste conservée dans l’historique.')
              setError('')
            }}
          />
        ) : null}
      </section>
    </main>
  )
}
