import { useCallback, useEffect, useState } from 'react'
import { ApiError } from '../../shared/api/client'
import { useSchoolBranding } from '../setup/school-branding'
import { useCurrentUser } from '../auth/components/useCurrentUser'
import { listAcademicClasses, type AcademicClass } from '../classes/classes.service'
import { listAcademicYears, type AcademicYear } from '../enrollments/enrollment.service'
import { getMyTeacherAssignments } from '../teachers/teacher-portal.service'
import {
  createTimetableSession, listMyTimetableSessions, listTeacherAssignmentsByClass,
  listTimetableClassOptions, listTimetableSessions, publishTimetableSession,
  type TeacherAssignment, type TimetableClassOption, type TimetableSession,
} from './timetable.service'
import './TimetablePage.css'

function localDate(value: Date): string {
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}-${String(value.getDate()).padStart(2, '0')}`
}
function errorMessage(reason: unknown): string {
  if (reason instanceof ApiError) {
    if (reason.status === 401) return 'Votre session a expiré. Reconnectez-vous.'
    if (reason.status === 403) return 'Votre rôle ne permet pas cette opération.'
    if (reason.status === 409 || reason.status === 400) return reason.message
  }
  return 'Le service d’emploi du temps est momentanément indisponible.'
}
function statusLabel(status: TimetableSession['status']): string {
  const labels: Record<TimetableSession['status'], string> = {
    DRAFT: 'Brouillon', PUBLISHED: 'Publié', HELD: 'Tenue',
    POSTPONED: 'Reportée', CANCELLED: 'Annulée', CLOSED: 'Clôturée',
  }
  return labels[status]
}

export default function TimetablePage() {
  const { branding } = useSchoolBranding()
  const user = useCurrentUser()
  const canManage = user.role === 'ADMIN' || user.role === 'DIRECTION'
  const [today] = useState(() => localDate(new Date()))
  const [dateFrom, setDateFrom] = useState(today)
  const [dateTo, setDateTo] = useState(today)
  const [sessions, setSessions] = useState<TimetableSession[]>([])
  const [classes, setClasses] = useState<AcademicClass[]>([])
  const [years, setYears] = useState<AcademicYear[]>([])
  const [assignments, setAssignments] = useState<TeacherAssignment[]>([])
  const [classOptions, setClassOptions] = useState<TimetableClassOption[]>([])
  const [optionId, setOptionId] = useState('')
  const [classId, setClassId] = useState('')
  const [assignmentId, setAssignmentId] = useState('')
  const [yearId, setYearId] = useState('')
  const [sessionDate, setSessionDate] = useState(today)
  const [startsAt, setStartsAt] = useState('08:00')
  const [endsAt, setEndsAt] = useState('09:00')
  const [room, setRoom] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [publishingId, setPublishingId] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const refresh = useCallback(async () => {
    const result = canManage
      ? await listTimetableSessions({ date_from: dateFrom, date_to: dateTo })
      : await listMyTimetableSessions({ date_from: dateFrom, date_to: dateTo })
    setSessions(result.items)
  }, [canManage, dateFrom, dateTo])

  useEffect(() => {
    let active = true
    async function load() {
      setLoading(true)
      setError('')
      try {
        const [result, loadedClasses, loadedYears, loadedAssignments] = await Promise.all([
          canManage ? listTimetableSessions({ date_from: dateFrom, date_to: dateTo }) : listMyTimetableSessions({ date_from: dateFrom, date_to: dateTo }),
          canManage ? listAcademicClasses() : Promise.resolve([]),
          canManage ? listAcademicYears() : Promise.resolve([]),
          canManage ? Promise.resolve([]) : getMyTeacherAssignments(),
        ])
        if (!active) return
        setSessions(result.items)
        setClasses(loadedClasses)
        setYears(loadedYears)
        setAssignments(loadedAssignments)
        setClassId((current) => current || loadedClasses[0]?.id || '')
        setYearId((current) => current || loadedYears.find((year) => year.status === 'ACTIVE')?.id || loadedYears[0]?.id || '')
      } catch (reason) {
        if (active) setError(errorMessage(reason))
      } finally {
        if (active) setLoading(false)
      }
    }
    void load()
    return () => { active = false }
  }, [canManage, dateFrom, dateTo])

  useEffect(() => {
    let active = true
    if (!canManage || !classId) return
    Promise.all([listTeacherAssignmentsByClass(classId), listTimetableClassOptions(classId)])
      .then(([rows, options]) => {
        if (!active) return
        setAssignments(rows)
        setClassOptions(options)
        setOptionId('')
        setAssignmentId(rows[0] ? `${rows[0].teacher_user_id}:${rows[0].subject_id}:${rows[0].academic_year_id}` : '')
        setYearId(rows[0]?.academic_year_id ?? '')
      })
      .catch((reason: unknown) => { if (active) setError(errorMessage(reason)) })
    return () => { active = false }
  }, [canManage, classId])

  const selectedAssignment = assignments.find(
    (item) => `${item.teacher_user_id}:${item.subject_id}:${item.academic_year_id}` === assignmentId,
  )

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selectedAssignment) return
    setSaving(true); setError(''); setNotice('')
    try {
      const created = await createTimetableSession({
        academic_class_id: classId,
        academic_option_id: optionId || null,
        subject_id: selectedAssignment.subject_id,
        teacher_user_id: selectedAssignment.teacher_user_id,
        academic_year_id: yearId || selectedAssignment.academic_year_id,
        session_date: sessionDate, starts_at: startsAt, ends_at: endsAt,
        room: room.trim() || null,
      })
      setNotice(`Séance créée en brouillon : ${created.session_date}, ${created.starts_at}–${created.ends_at}.`)
      await refresh()
    } catch (reason) { setError(errorMessage(reason)) }
    finally { setSaving(false) }
  }

  async function publish(id: string) {
    setPublishingId(id); setError(''); setNotice('')
    try {
      await publishTimetableSession(id)
      setNotice('Séance publiée. Elle est désormais visible dans le planning des enseignants.')
      await refresh()
    } catch (reason) { setError(errorMessage(reason)) }
    finally { setPublishingId('') }
  }

  return (
    <section className="timetable-page" aria-labelledby="timetable-title">
      <header className="timetable-page__header">
        <div>
          <p className="timetable-page__eyebrow">{branding.platform_name} · Organisation pédagogique</p>
          <h1 id="timetable-title">Emploi du temps</h1>
          <p>Planifiez les séances, contrôlez les conflits et publiez le planning.</p>
        </div>
      </header>
      {error ? <div className="timetable-page__alert" role="alert">{error}</div> : null}
      {notice ? <p className="timetable-page__notice" role="status">{notice}</p> : null}
      {canManage ? (
        <section className="timetable-page__panel" aria-labelledby="timetable-create-title">
          <h2 id="timetable-create-title">Planifier une séance</h2>
          <form className="timetable-page__form" onSubmit={submit}>
            <label><span>Classe</span><select required value={classId} onChange={(event) => { setClassId(event.target.value); setAssignments([]); setClassOptions([]); setOptionId(''); setAssignmentId('') }}>{classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
            <label><span>Groupe / option (facultatif)</span><select value={optionId} onChange={(event) => setOptionId(event.target.value)}><option value="">Toute la classe</option>{classOptions.map((option) => <option key={option.id} value={option.id}>{option.name}</option>)}</select></label>
            <label><span>Affectation enseignant / matière</span><select required value={assignmentId} onChange={(event) => { setAssignmentId(event.target.value); const selected = assignments.find((item) => `${item.teacher_user_id}:${item.subject_id}:${item.academic_year_id}` === event.target.value); if (selected) setYearId(selected.academic_year_id) }}>{assignments.map((item) => <option key={`${item.teacher_user_id}:${item.subject_id}:${item.academic_year_id}`} value={`${item.teacher_user_id}:${item.subject_id}:${item.academic_year_id}`}>{item.subject_label ?? 'Matière'} — {item.teacher_user_id.slice(0, 8)}</option>)}</select></label>
            <label><span>Année scolaire</span><select required value={yearId} onChange={(event) => setYearId(event.target.value)}>{years.filter((year) => year.id === selectedAssignment?.academic_year_id).map((year) => <option key={year.id} value={year.id}>{year.label} · {year.status}</option>)}</select></label>
            <label><span>Date</span><input required type="date" value={sessionDate} onChange={(event) => setSessionDate(event.target.value)} /></label>
            <label><span>Début</span><input required type="time" value={startsAt} onChange={(event) => setStartsAt(event.target.value)} /></label>
            <label><span>Fin</span><input required type="time" value={endsAt} onChange={(event) => setEndsAt(event.target.value)} /></label>
            <label><span>Salle (facultatif)</span><input maxLength={80} value={room} onChange={(event) => setRoom(event.target.value)} placeholder="Ex. Salle 12" /></label>
            <button type="submit" disabled={saving || !classId || !selectedAssignment || !yearId}>{saving ? 'Enregistrement…' : 'Créer le brouillon'}</button>
          </form>
          {assignments.length === 0 ? <p className="timetable-page__hint">Aucune affectation active classe/matière. Configurez d’abord les affectations enseignants.</p> : null}
        </section>
      ) : null}
      <section className="timetable-page__panel" aria-labelledby="timetable-list-title">
        <div className="timetable-page__list-heading">
          <div><h2 id="timetable-list-title">{canManage ? 'Séances planifiées' : 'Mon planning'}</h2><p>{sessions.length} séance(s) sur la période sélectionnée.</p></div>
          <div className="timetable-page__filters">
            <label><span>Du</span><input type="date" value={dateFrom} onChange={(event) => setDateFrom(event.target.value)} /></label>
            <label><span>Au</span><input type="date" value={dateTo} onChange={(event) => setDateTo(event.target.value)} /></label>
          </div>
        </div>
        {loading ? <p role="status" aria-busy="true">Chargement du planning…</p> : null}
        {!loading && sessions.length === 0 ? <p>Aucune séance enregistrée pour cette période.</p> : null}
        {sessions.length > 0 ? (
          <ul className="timetable-page__sessions">
            {sessions.map((session) => (
              <li key={session.id}>
                <div className="timetable-page__time"><strong>{session.starts_at.slice(0, 5)}</strong><span>{session.ends_at.slice(0, 5)}</span></div>
                <div className="timetable-page__session-main">
                  <strong>{session.session_date}</strong>
                  <span>Classe : {classes.find((item) => item.id === session.academic_class_id)?.name ?? assignments.find((item) => item.academic_class_id === session.academic_class_id)?.academic_class_label ?? 'Classe'}</span>
                  <span>Matière : {assignments.find((item) => item.subject_id === session.subject_id)?.subject_label ?? 'Matière'}</span>
                  {session.academic_option_id ? <span>Groupe : {classOptions.find((option) => option.id === session.academic_option_id)?.name ?? 'Option'}</span> : null}
                  {session.room ? <span>Salle : {session.room}</span> : null}
                </div>
                <span className={`timetable-page__status timetable-page__status--${session.status.toLowerCase()}`}>{statusLabel(session.status)}</span>
                {canManage && session.status === 'DRAFT' ? <button type="button" disabled={publishingId === session.id} onClick={() => void publish(session.id)}>{publishingId === session.id ? 'Publication…' : 'Publier'}</button> : null}
              </li>
            ))}
          </ul>
        ) : null}
      </section>
    </section>
  )
}
