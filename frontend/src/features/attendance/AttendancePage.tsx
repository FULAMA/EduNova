import { useCallback, useContext, useEffect, useRef, useState } from 'react'
import './AttendancePage.css'

import { ApiError } from '../../shared/api/client'
import { CurrentUserContext } from '../auth/components/current-user.context'
import {
  enqueueOfflineAttendance, listOfflineAttendance, loadOfflineAttendanceContext,
  loadOfflineAttendanceRoster, removeOfflineAttendance, saveOfflineAttendanceContext,
  saveOfflineAttendanceRoster, setOfflineAttendanceState, type OfflineAttendanceBatch,
} from './offline-attendance-queue'
import { listAcademicClasses, type AcademicClass } from '../classes/classes.service'
import { listAcademicPeriods, type AcademicPeriod } from '../academic-catalogues/academic-catalogue.service'
import { listAcademicYears, type AcademicYear } from '../enrollments/enrollment.service'
import { listStudents } from '../students/services/student.service'
import type { Student } from '../students/types/student.types'
import {
  getAttendanceStatistics,
  getStudentAcademicRisk,
  listStudentAttendance,
  correctAttendance,
  recordAttendance,
  type AttendanceRecord,
  type AcademicRisk,
  type AttendanceStatistics,
  type AttendanceStatus,
  type AttendanceRosterEntry,
  getAttendanceRoster,
  recordClassAttendance,
  type BulkAttendanceInput,
} from './attendance.service'

const emptyStats: AttendanceStatistics = {
  total_sessions: 0,
  absences: 0,
  justified_absences: 0,
  unjustified_absences: 0,
  lates: 0,
  attendance_rate: null,
}

function errorText(error: unknown): string {
  if (error instanceof ApiError && error.status === 401) return 'Votre session a expire. Reconnectez-vous.'
  if (error instanceof ApiError && error.status === 403) return 'Votre compte ne peut pas gerer les presences.'
  if (error instanceof ApiError && error.status === 404) return 'Eleve, periode ou releve introuvable dans votre etablissement.'
  if (error instanceof ApiError && error.status === 409) return 'Ce pointage existe deja ou est en conflit.'
  if (error instanceof ApiError && error.status >= 500) return 'Le serveur ne repond pas correctement. Reessayez dans un instant.'
  return 'Les donnees de presence ne peuvent pas etre chargees.'
}

function statusLabel(status: AttendanceStatus): string {
  return status === 'PRESENT' ? 'Present' : status === 'ABSENT' ? 'Absent' : 'En retard'
}

export default function AttendancePage() {
  const user = useContext(CurrentUserContext)
  const [students, setStudents] = useState<Student[]>([])
  const [classes, setClasses] = useState<AcademicClass[]>([])
  const [years, setYears] = useState<AcademicYear[]>([])
  const [periods, setPeriods] = useState<AcademicPeriod[]>([])
  const [studentId, setStudentId] = useState('')
  const [classId, setClassId] = useState('')
  const [yearId, setYearId] = useState('')
  const [periodId, setPeriodId] = useState('')
  const [attendanceDate, setAttendanceDate] = useState('')
  const [status, setStatus] = useState<AttendanceStatus>('PRESENT')
  const [stats, setStats] = useState<AttendanceStatistics>(emptyStats)
  const [risk, setRisk] = useState<AcademicRisk | null>(null)
  const [riskLoading, setRiskLoading] = useState(false)
  const [records, setRecords] = useState<AttendanceRecord[]>([])
  const [attendanceRevision, setAttendanceRevision] = useState(0)
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [correctingId, setCorrectingId] = useState<string | null>(null)
  const correctingIdRef = useRef<string | null>(null)
  const [error, setError] = useState('')
  const [roster, setRoster] = useState<AttendanceRosterEntry[]>([])
  const [rosterDrafts, setRosterDrafts] = useState<Record<string, { status: AttendanceStatus | ''; justified: boolean }>>({})
  const [rosterLoading, setRosterLoading] = useState(false)
  const [bulkSubmitting, setBulkSubmitting] = useState(false)
  const [bulkSuccess, setBulkSuccess] = useState('')
  const [offlineMode, setOfflineMode] = useState(!navigator.onLine)
  const [queuedBatches, setQueuedBatches] = useState<OfflineAttendanceBatch[]>([])
  const [syncingOffline, setSyncingOffline] = useState(false)
  const [offlineNotice, setOfflineNotice] = useState('')
  const syncingOfflineRef = useRef(false)

  const refreshOfflineQueue = useCallback(async () => {
    if (!user?.id) return
    try { setQueuedBatches(await listOfflineAttendance(user.id)) }
    catch { setOfflineNotice("Le stockage hors ligne sécurisé n'est pas disponible sur cet appareil.") }
  }, [user])

  const queueOfflinePayload = useCallback(async (payload: BulkAttendanceInput) => {
    if (!user?.id) {
      setError("Reconnectez-vous pour identifier votre compte avant de mettre un pointage en attente.")
      return
    }
    try {
      await enqueueOfflineAttendance(user.id, payload)
      setOfflineNotice("Pointage conservé localement sous forme chiffrée. Il sera synchronisé au retour de la connexion.")
      setBulkSuccess(`${payload.entries.length} pointage(s) mis en attente de synchronisation.`)
      await refreshOfflineQueue()
      if ('serviceWorker' in navigator) {
        try {
          const registration = await navigator.serviceWorker.getRegistration()
          const syncRegistration = registration as (ServiceWorkerRegistration & { sync?: { register: (tag: string) => Promise<void> } }) | undefined
          await syncRegistration?.sync?.register('edunova-attendance-sync')
        } catch { /* Le retour de l'application en ligne déclenchera aussi la synchronisation. */ }
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Impossible de conserver le pointage hors ligne.")
    }
  }, [user, refreshOfflineQueue])

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [loadedStudents, loadedClasses, loadedYears, loadedPeriods] = await Promise.all([
        listStudents(), listAcademicClasses(), listAcademicYears(), listAcademicPeriods(),
      ])
      setStudents(loadedStudents)
      setClasses(loadedClasses)
      setYears(loadedYears)
      setPeriods(loadedPeriods)
      setOfflineMode(false)
      setOfflineNotice('')
      if (user?.id) {
        const offlineContext = {
          students: loadedStudents.filter((student) => student.status === 'active').map((student) => ({
            id: student.id, firstName: student.firstName, lastName: student.lastName,
            email: null, status: 'active' as const,
          })),
          classes: loadedClasses,
          years: loadedYears,
          periods: loadedPeriods,
        }
        void saveOfflineAttendanceContext(user.id, offlineContext).catch(() => {
          setOfflineNotice("Le cache local chiffré n'a pas pu être actualisé.")
        })
      }
      setStudentId((current) => current || loadedStudents.find((student) => student.status === 'active')?.id || loadedStudents[0]?.id || '')
      setClassId((current) => current || loadedClasses.find((item) => item.active)?.id || '')
      const initialYearId = loadedYears.find((year) => year.status === 'ACTIVE')?.id || loadedYears[0]?.id || ''
      const initialPeriod = loadedPeriods.find(
        (period) => !period.academic_year_id || period.academic_year_id === initialYearId,
      )
      setYearId((current) => current || initialYearId)
      setPeriodId((current) => current || initialPeriod?.id || '')
    } catch (reason) {
      const canUseOffline = !navigator.onLine || reason instanceof TypeError
        || (reason instanceof ApiError && reason.status >= 500)
      const cached = user?.id && canUseOffline ? await loadOfflineAttendanceContext(user.id) : null
      if (cached) {
        setStudents(cached.students)
        setClasses(cached.classes)
        setYears(cached.years)
        setPeriods(cached.periods)
        setStudentId((current) => current || cached.students.find((student) => student.status === 'active')?.id || cached.students[0]?.id || '')
        setClassId((current) => current || cached.classes.find((item) => item.active)?.id || '')
        const initialYearId = cached.years.find((year) => year.status === 'ACTIVE')?.id || cached.years[0]?.id || ''
        const initialPeriod = cached.periods.find((period) => !period.academic_year_id || period.academic_year_id === initialYearId)
        setYearId((current) => current || initialYearId)
        setPeriodId((current) => current || initialPeriod?.id || '')
        setOfflineMode(true)
        setOfflineNotice("Mode hors ligne : données de référence issues du dernier chargement chiffré sur cet appareil.")
        setError('')
      } else {
        setError(errorText(reason))
      }
    } finally {
      setLoading(false)
    }
  }, [user])

  useEffect(() => { queueMicrotask(() => void load()) }, [load])
  const syncPendingAttendance = useCallback(async () => {
    if (!user?.id || !navigator.onLine || syncingOfflineRef.current) return
    syncingOfflineRef.current = true
    setSyncingOffline(true)
    let synced = 0
    try {
      const batches = await listOfflineAttendance(user.id)
      for (const batch of batches.filter((item) => item.state === 'PENDING')) {
        try {
          await recordClassAttendance(batch.payload)
          await removeOfflineAttendance(user.id, batch.id)
          synced += 1
        } catch (reason) {
          if (reason instanceof ApiError && reason.status === 409) {
            try {
              const actual = await getAttendanceRoster(
                batch.payload.academic_class_id, batch.payload.academic_period_id, batch.payload.attendance_date,
              )
              const actualByStudent = new Map(actual.map((entry) => [entry.student_id, entry]))
              const alreadySaved = batch.payload.entries.every((entry) => {
                const current = actualByStudent.get(entry.student_id)
                return current?.status === entry.status && current.justified === entry.justified
              })
              if (alreadySaved) {
                await removeOfflineAttendance(user.id, batch.id)
                synced += 1
              } else {
                await setOfflineAttendanceState(user.id, batch.id, 'CONFLICT',
                  "Le serveur contient des statuts différents. Vérification humaine requise avant toute nouvelle tentative.")
              }
            } catch {
              break
            }
          } else if (reason instanceof ApiError && reason.status >= 400 && reason.status < 500) {
            await setOfflineAttendanceState(user.id, batch.id, 'FAILED', reason.message)
          } else {
            break
          }
        }
      }
      const remaining = await listOfflineAttendance(user.id)
      setQueuedBatches(remaining)
      setOfflineMode(false)
      if (synced > 0) setBulkSuccess(`${synced} lot(s) de présence synchronisé(s).`)
      if (remaining.some((item) => item.state === 'CONFLICT')) {
        setOfflineNotice("Certains lots nécessitent une vérification manuelle.")
      } else {
        setOfflineNotice('')
      }
    } catch {
      setOfflineMode(!navigator.onLine)
    } finally {
      syncingOfflineRef.current = false
      setSyncingOffline(false)
    }
  }, [user])

  useEffect(() => {
    queueMicrotask(() => {
      void refreshOfflineQueue()
      if (navigator.onLine) void syncPendingAttendance()
    })
    const handleOnline = () => {
      setOfflineMode(false)
      void load()
      void syncPendingAttendance()
    }
    const handleOffline = () => setOfflineMode(true)
    const handleServiceWorkerMessage = (event: MessageEvent) => {
      if (event.data?.type === 'EDUNOVA_SYNC_ATTENDANCE') void syncPendingAttendance()
    }
    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)
    navigator.serviceWorker?.addEventListener('message', handleServiceWorkerMessage)
    return () => {
      window.removeEventListener('online', handleOnline)
      window.removeEventListener('offline', handleOffline)
      navigator.serviceWorker?.removeEventListener('message', handleServiceWorkerMessage)
    }
  }, [user?.id, load, refreshOfflineQueue, syncPendingAttendance])

  useEffect(() => {
    let current = true
    queueMicrotask(() => {
      if (!current) return
      setStats(emptyStats)
      setRecords([])
      setRisk(null)
      setRiskLoading(false)
      if (!studentId || !periodId) return
      void getAttendanceStatistics(studentId, periodId)
        .then((value) => { if (current) setStats(value) })
        .catch((reason: unknown) => { if (current) setError(errorText(reason)) })
      void listStudentAttendance(studentId, periodId)
        .then((value) => { if (current) setRecords(value) })
        .catch((reason: unknown) => { if (current) setError(errorText(reason)) })
      setRiskLoading(true)
      void getStudentAcademicRisk(studentId, periodId)
        .then((value) => { if (current) setRisk(value) })
        .catch(() => { if (current) setRisk(null) })
        .finally(() => { if (current) setRiskLoading(false) })
    })
    return () => { current = false }
  }, [studentId, periodId, attendanceRevision])

  const loadRoster = async () => {
    if (!classId || !periodId || !attendanceDate) {
      setError('Sélectionnez une classe, une période et une date avant de charger la liste.')
      return
    }
    setRosterLoading(true)
    setBulkSuccess('')
    setError('')
    try {
      const loaded = await getAttendanceRoster(classId, periodId, attendanceDate)
      setRoster(loaded)
      setRosterDrafts(Object.fromEntries(loaded.filter((entry) => entry.status === null).map((entry) => [
        entry.student_id, { status: '', justified: false },
      ])))
      if (user?.id) void saveOfflineAttendanceRoster(user.id, classId, periodId, attendanceDate, loaded).catch(() => {
        setOfflineNotice("Le roster n'a pas pu être mis en cache localement.")
      })
      if (loaded.length === 0) setBulkSuccess('Aucun élève actif dans cette classe pour cette année.')
    } catch (reason) {
      const canUseOffline = !navigator.onLine || reason instanceof TypeError
        || (reason instanceof ApiError && reason.status >= 500)
      const cached = user?.id && canUseOffline
        ? await loadOfflineAttendanceRoster(user.id, classId, periodId, attendanceDate)
        : null
      if (cached) {
        setRoster(cached)
        setRosterDrafts(Object.fromEntries(cached.filter((entry) => entry.status === null).map((entry) => [
          entry.student_id, { status: '', justified: false },
        ])))
        setOfflineMode(true)
        setOfflineNotice("Liste issue du dernier roster chiffré. Vérifiez les conflits lors de la synchronisation.")
        setError('')
      } else {
        setError(errorText(reason))
      }
    } finally {
      setRosterLoading(false)
    }
  }

  const markPendingAsPresent = () => {
    setRosterDrafts((current) => Object.fromEntries(Object.entries(current).map(([studentId, draft]) => [
      studentId, { ...draft, status: 'PRESENT' as const, justified: false },
    ])))
  }

  const submitBulk = async () => {
    const pending = roster.filter((entry) => entry.status === null)
    if (pending.length === 0) {
      setError('Aucun nouveau pointage à enregistrer pour cette date.')
      return
    }
    if (pending.some((entry) => !rosterDrafts[entry.student_id]?.status)) {
      setError('Attribuez un statut à chaque élève non encore pointé.')
      return
    }
    const payload: BulkAttendanceInput = {
      academic_class_id: classId, academic_year_id: yearId,
      academic_period_id: periodId, attendance_date: attendanceDate,
      entries: pending.map((entry) => ({
        student_id: entry.student_id,
        status: rosterDrafts[entry.student_id].status as AttendanceStatus,
        justified: rosterDrafts[entry.student_id].status === 'PRESENT' ? false : rosterDrafts[entry.student_id].justified,
      })),
    }
    setBulkSubmitting(true)
    setError('')
    setBulkSuccess('')
    try {
      if (!navigator.onLine) {
        await queueOfflinePayload(payload)
        return
      }
      const saved = await recordClassAttendance(payload)
      await loadRoster()
      setBulkSuccess(saved.length + ' présence(s) enregistrée(s). Auteur et historique conservés.')
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 409) {
        await loadRoster()
        setError(errorText(reason))
      } else if (!(reason instanceof ApiError) || reason.status >= 500) {
        await queueOfflinePayload(payload)
      } else {
        setError(errorText(reason))
      }
    } finally {
      setBulkSubmitting(false)
    }
  }

  const retryOfflineBatch = async (batch: OfflineAttendanceBatch) => {
    if (!user?.id) return
    await setOfflineAttendanceState(user.id, batch.id, 'PENDING')
    await refreshOfflineQueue()
    if (navigator.onLine) void syncPendingAttendance()
  }

  const removeOfflineBatch = async (batch: OfflineAttendanceBatch) => {
    if (!user?.id) return
    await removeOfflineAttendance(user.id, batch.id)
    await refreshOfflineQueue()
  }

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const singlePayload: BulkAttendanceInput = {
      academic_class_id: classId, academic_year_id: yearId,
      academic_period_id: periodId, attendance_date: attendanceDate,
      entries: [{ student_id: studentId, status, justified: false }],
    }
    setSubmitting(true)
    setError('')
    try {
      if (!navigator.onLine) {
        await queueOfflinePayload(singlePayload)
        return
      }
      await recordAttendance({
        student_id: studentId, academic_class_id: classId, academic_year_id: yearId,
        academic_period_id: periodId, attendance_date: attendanceDate, status,
      })
      setAttendanceRevision((value) => value + 1)
    } catch (reason) {
      if (!(reason instanceof ApiError) || reason.status >= 500) {
        await queueOfflinePayload(singlePayload)
      } else {
        setError(errorText(reason))
      }
    } finally {
      setSubmitting(false)
    }
  }

  const correct = async (record: AttendanceRecord) => {
    if (!navigator.onLine) {
      setError("Les corrections de pointage exigent une connexion active pour vérifier la version et conserver l'audit.")
      return
    }
    if (correctingIdRef.current) return
    correctingIdRef.current = record.id
    setCorrectingId(record.id)
    setError('')
    try {
      await correctAttendance(record.id, record.status, record.justified ?? false, record.version)
      setAttendanceRevision((value) => value + 1)
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      correctingIdRef.current = null
      setCorrectingId(null)
    }
  }

  return (
    <main className="attendance-page">
      <header><p>Établissement</p><h1>Présences et absences</h1><p>Les taux sont recalcules par l API a partir des releves persistés.</p></header>
      {loading ? <p className="attendance-page__status" role="status" aria-busy="true">Chargement des donnees...</p> : null}
      {error ? <div className="attendance-page__alert" role="alert"><span>{error}</span><button type="button" onClick={() => void load()}>Reessayer</button></div> : null}
      {offlineMode ? <div className="attendance-page__offline-banner" role="status">Mode hors ligne — seuls les pointages sont mis en attente. Les corrections et validations critiques restent bloquées jusqu’au retour du réseau.</div> : null}
      {offlineNotice ? <p className="attendance-page__offline-notice" role="status">{offlineNotice}</p> : null}
      {queuedBatches.length > 0 ? <section className="attendance-page__section attendance-page__offline-queue">
        <div className="attendance-page__offline-queue-header"><h2>Synchronisation des pointages</h2>
          <button type="button" onClick={() => void syncPendingAttendance()} disabled={!navigator.onLine || syncingOffline}>
            {syncingOffline ? 'Synchronisation…' : 'Synchroniser maintenant'}
          </button>
        </div>
        <p>{queuedBatches.length} lot(s) conservé(s) localement avec chiffrement AES-GCM.</p>
        {queuedBatches.map((batch) => <article key={batch.id}>
          <span>{batch.payload.entries.length} élève(s) · {batch.payload.attendance_date}</span>
          <strong className={`attendance-page__offline-state attendance-page__offline-state--${batch.state.toLowerCase()}`}>{batch.state}</strong>
          {batch.lastError ? <small>{batch.lastError}</small> : null}
          {batch.state === 'FAILED' ? <button type="button" onClick={() => void retryOfflineBatch(batch)}>Réessayer</button> : null}
          {batch.state !== 'PENDING' ? <button type="button" className="attendance-page__secondary" onClick={() => void removeOfflineBatch(batch)}>Supprimer après vérification</button> : null}
        </article>)}
      </section> : null}
      <section className="attendance-page__section attendance-page__section--form" aria-labelledby="attendance-bulk-title">
        <h2 id="attendance-bulk-title">Pointage collectif de la classe</h2>
        <p className="attendance-page__section-intro">Un membre autorisé du bureau de direction peut charger la liste, marquer les statuts et enregistrer les nouveaux pointages en une seule opération.</p>
        <div className="attendance-page__form">
          <label className="attendance-page__field"><span>Classe</span><select value={classId} onChange={(event) => { setClassId(event.target.value); setRoster([]); setBulkSuccess('') }}><option value="">Sélectionner une classe</option>{classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
          <label className="attendance-page__field"><span>Année scolaire</span><select value={yearId} onChange={(event) => { const nextYearId = event.target.value; setYearId(nextYearId); const nextPeriod = periods.find((period) => !period.academic_year_id || period.academic_year_id === nextYearId); setPeriodId(nextPeriod?.id || ''); setRoster([]); setBulkSuccess('') }}>{years.map((year) => <option key={year.id} value={year.id}>{year.label} ({year.status})</option>)}</select></label>
          <label className="attendance-page__field"><span>Période</span><select value={periodId} onChange={(event) => { setPeriodId(event.target.value); setRoster([]); setBulkSuccess('') }}>{periods.filter((period) => !period.academic_year_id || period.academic_year_id === yearId).map((period) => <option key={period.id} value={period.id}>{period.name}</option>)}</select></label>
          <label className="attendance-page__field"><span>Date de présence</span><input type="date" value={attendanceDate} onChange={(event) => { setAttendanceDate(event.target.value); setRoster([]); setBulkSuccess('') }} /></label>
          <button className="attendance-page__submit" type="button" onClick={() => void loadRoster()} disabled={rosterLoading || !classId || !yearId || !periodId || !attendanceDate}>{rosterLoading ? 'Chargement…' : 'Charger la liste'}</button>
        </div>
        {bulkSuccess ? <p className="attendance-page__success" role="status">{bulkSuccess}</p> : null}
        {roster.length > 0 ? (
          <>
            <div className="attendance-page__roster-toolbar">
              <span>{roster.filter((entry) => entry.status !== null).length} déjà pointé(s) · {roster.filter((entry) => entry.status === null).length} à traiter</span>
              <button type="button" className="attendance-page__secondary" onClick={markPendingAsPresent} disabled={roster.every((entry) => entry.status !== null)}>Marquer les non-pointés présents</button>
            </div>
            <div className="attendance-page__roster-wrap">
              <table className="attendance-page__roster">
                <thead><tr><th>Élève</th><th>Statut</th><th>Absence / retard justifié</th></tr></thead>
                <tbody>{roster.map((entry) => {
                  const existing = entry.status !== null
                  const draft = rosterDrafts[entry.student_id] || { status: '', justified: false }
                  const currentStatus = existing ? entry.status : draft.status
                  return <tr key={entry.student_id}>
                    <td>{entry.last_name} {entry.first_name}</td>
                    <td>{existing ? <span className="attendance-page__status-pill">{statusLabel(entry.status as AttendanceStatus)} · déjà enregistré</span> : (
                      <select aria-label={'Statut de ' + entry.first_name + ' ' + entry.last_name} value={draft.status} onChange={(event) => setRosterDrafts((current) => ({ ...current, [entry.student_id]: { ...draft, status: event.target.value as AttendanceStatus | '', justified: event.target.value === 'PRESENT' ? false : draft.justified } }))}>
                        <option value="">Choisir…</option><option value="PRESENT">Présent</option><option value="ABSENT">Absent</option><option value="LATE">En retard</option>
                      </select>
                    )}</td>
                    <td>{existing ? (entry.justified ? 'Oui' : 'Non') : <label className="attendance-page__checkbox"><input type="checkbox" checked={draft.justified} disabled={!currentStatus || currentStatus === 'PRESENT'} onChange={(event) => setRosterDrafts((current) => ({ ...current, [entry.student_id]: { ...draft, justified: event.target.checked } }))} /> Justifié</label>}</td>
                  </tr>
                })}</tbody>
              </table>
            </div>
            <button className="attendance-page__submit" type="button" onClick={() => void submitBulk()} disabled={bulkSubmitting || roster.every((entry) => entry.status !== null)}>{bulkSubmitting ? 'Enregistrement…' : 'Enregistrer ' + roster.filter((entry) => entry.status === null).length + ' nouveau(x) pointage(s)'}</button>
          </>
        ) : null}
      </section>

      <section className="attendance-page__section attendance-page__section--form" aria-labelledby="attendance-form-title">
        <h2 id="attendance-form-title">Enregistrer un releve</h2>
        <p className="attendance-page__section-intro">Selectionnez le contexte avant de saisir la presence du jour.</p>
        <form className="attendance-page__form" onSubmit={submit}>
          <label className="attendance-page__field"><span>Eleve</span><select required value={studentId} onChange={(event) => setStudentId(event.target.value)}>{students.map((student) => <option key={student.id} value={student.id}>{student.firstName} {student.lastName}</option>)}</select></label>
          <label className="attendance-page__field"><span>Classe</span><select required value={classId} onChange={(event) => setClassId(event.target.value)}><option value="">Sélectionner une classe</option>{classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
          <label className="attendance-page__field"><span>Annee scolaire</span><select required value={yearId} onChange={(event) => { const nextYearId = event.target.value; setYearId(nextYearId); const nextPeriod = periods.find((period) => !period.academic_year_id || period.academic_year_id === nextYearId); setPeriodId(nextPeriod?.id || '') }}>{years.map((year) => <option key={year.id} value={year.id}>{year.label} ({year.status})</option>)}</select></label>
          <label className="attendance-page__field"><span>Periode</span><select required value={periodId} onChange={(event) => setPeriodId(event.target.value)}>{periods.filter((period) => !period.academic_year_id || period.academic_year_id === yearId).map((period) => <option key={period.id} value={period.id}>{period.name}</option>)}</select></label>
          <label className="attendance-page__field"><span>Date</span><input required type="date" value={attendanceDate} onChange={(event) => setAttendanceDate(event.target.value)} /></label>
          <label className="attendance-page__field"><span>Statut</span><select value={status} onChange={(event) => setStatus(event.target.value as AttendanceStatus)}><option value="PRESENT">Present</option><option value="ABSENT">Absent</option><option value="LATE">En retard</option></select></label>
          <button className="attendance-page__submit" type="submit" disabled={submitting || !studentId || !classId || !yearId || !periodId}>{submitting ? 'Enregistrement...' : 'Enregistrer la presence'}</button>
        </form>
      </section>
      <section className="attendance-page__section" aria-labelledby="attendance-stats-title">
        <h2 id="attendance-stats-title">Statistiques de l eleve</h2>
        <div className="attendance-page__stats-grid"><div><span>Total releves</span><strong>{stats.total_sessions}</strong></div><div><span>Absences</span><strong>{stats.absences}</strong></div><div><span>Justifiees</span><strong>{stats.justified_absences}</strong></div><div><span>Retards</span><strong>{stats.lates}</strong></div><div className="attendance-page__stat--highlight"><span>Taux de presence</span><strong>{stats.attendance_rate === null ? '--' : `${stats.attendance_rate}%`}</strong></div></div>
      </section>
      <section className="attendance-page__section" aria-labelledby="academic-risk-title">
        <h2 id="academic-risk-title">Risque académique</h2>
        {riskLoading ? <p role="status" aria-busy="true">Calcul du risque…</p> : null}
        {!riskLoading && risk ? (
          <>
            <div className="attendance-page__risk-summary"><strong>{risk.level}</strong><span>Score {risk.score}</span></div>
            <ul>{risk.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>
          </>
        ) : null}
        {!riskLoading && !risk ? <p>Risque indisponible pour cette période.</p> : null}
      </section>
      <section className="attendance-page__section" aria-labelledby="attendance-history-title">
        <h2 id="attendance-history-title">Releves corrigibles</h2>
        <p className="attendance-page__section-intro">Les corrections utilisent la version actuelle du releve pour detecter les conflits.</p>
        {records.length === 0 ? <p>Aucun releve pour cette periode.</p> : (
          <ul className="attendance-page__records">
            {records.map((record) => (
              <li key={record.id}>
                <div className="attendance-page__record-meta"><strong>{record.attendance_date}</strong><span>Version {record.version}</span><span className={`attendance-page__status attendance-page__status--${record.status.toLowerCase()}`}>{statusLabel(record.status)}</span></div>
                <select
                  aria-label={`Statut du releve du ${record.attendance_date}`}
                  value={record.status}
                  disabled={correctingId === record.id}
                  onChange={(event) => {
                    const nextStatus = event.target.value as AttendanceStatus
                    void correct({
                      ...record,
                      status: nextStatus,
                      justified: nextStatus === 'PRESENT' ? false : record.justified,
                    })
                  }}
                >
                  <option value="PRESENT">Present</option>
                  <option value="ABSENT">Absent</option>
                  <option value="LATE">En retard</option>
                </select>
                <label className="attendance-page__checkbox">
                  <input
                    type="checkbox"
                    aria-label={`Absence justifiee du ${record.attendance_date}`}
                    checked={record.justified ?? false}
                    disabled={record.status === 'PRESENT' || correctingId === record.id}
                    onChange={(event) => void correct({ ...record, justified: event.target.checked })}
                  />
                  Justifiee
                </label>
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  )
}
