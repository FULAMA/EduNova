import { useEffect, useMemo, useState } from 'react'

import { ApiError } from '../../shared/api/client'
import {
  getAttendanceRoster,
  recordClassAttendance,
  type AttendanceRosterEntry,
  type AttendanceStatus,
} from '../attendance/attendance.service'
import {
  getMyGradeEntryPeriods,
  type TeacherAssignment,
  type TeacherGradePeriod,
} from './teacher-portal.service'
import './TeacherAttendancePanel.css'

type TeacherAttendancePanelProps = {
  assignments: TeacherAssignment[]
}

type ClassChoice = {
  key: string
  assignment: TeacherAssignment
  label: string
}

type DraftAttendance = {
  status: AttendanceStatus
  justified: boolean
}

function localDate(): string {
  const today = new Date()
  const month = String(today.getMonth() + 1).padStart(2, '0')
  const day = String(today.getDate()).padStart(2, '0')
  return `${today.getFullYear()}-${month}-${day}`
}

function assignmentKey(assignment: TeacherAssignment): string {
  return `${assignment.academic_class_id}:${assignment.academic_year_id}`
}

function statusLabel(status: AttendanceStatus): string {
  if (status === 'ABSENT') return 'Absent'
  if (status === 'LATE') return 'En retard'
  return 'Présent'
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError && error.status === 403) {
    return 'Cette affectation ne permet pas de faire l’appel. Contactez la direction.'
  }
  if (error instanceof ApiError && error.status === 409) {
    return 'Un autre relevé existe déjà pour cette classe et cette date. Rechargez la liste avant de continuer.'
  }
  if (error instanceof ApiError && error.status === 400) {
    return 'La date choisie doit se trouver dans la période scolaire sélectionnée.'
  }
  if (error instanceof ApiError && error.status === 401) {
    return 'Votre session a expiré. Reconnectez-vous puis reprenez l’appel.'
  }
  return 'L’appel n’a pas pu être chargé. Vérifiez votre connexion puis réessayez.'
}

export default function TeacherAttendancePanel({ assignments }: TeacherAttendancePanelProps) {
  const choices = useMemo<ClassChoice[]>(() => {
    const byClass = new Map<string, ClassChoice>()
    assignments.forEach((assignment) => {
      const key = assignmentKey(assignment)
      if (!byClass.has(key)) {
        byClass.set(key, {
          key,
          assignment,
          label: [assignment.academic_class_label ?? 'Classe', assignment.academic_year_label]
            .filter(Boolean)
            .join(' · '),
        })
      }
    })
    return [...byClass.values()]
  }, [assignments])

  const [selectedClassKey, setSelectedClassKey] = useState('')
  const [periods, setPeriods] = useState<TeacherGradePeriod[]>([])
  const [periodId, setPeriodId] = useState('')
  const [attendanceDate, setAttendanceDate] = useState(localDate)
  const [roster, setRoster] = useState<AttendanceRosterEntry[]>([])
  const [drafts, setDrafts] = useState<Record<string, DraftAttendance>>({})
  const [status, setStatus] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [confirming, setConfirming] = useState(false)
  const [saving, setSaving] = useState(false)
  const [reloadVersion, setReloadVersion] = useState(0)

  const selectedClass = choices.find((choice) => choice.key === selectedClassKey)

  useEffect(() => {
    if (choices.length === 0) {
      setSelectedClassKey('')
      return
    }
    if (!choices.some((choice) => choice.key === selectedClassKey)) {
      setSelectedClassKey(choices[0].key)
    }
  }, [choices, selectedClassKey])

  useEffect(() => {
    if (!selectedClass) {
      setPeriods([])
      setPeriodId('')
      setRoster([])
      setStatus('idle')
      return
    }

    let active = true
    setPeriods([])
    setPeriodId('')
    setRoster([])
    setStatus('loading')
    setError('')
    setNotice('')
    setConfirming(false)
    void getMyGradeEntryPeriods(selectedClass.assignment)
      .then((loaded) => {
        if (!active) return
        setPeriods(loaded)
        setPeriodId(loaded[0]?.id ?? '')
        setStatus('ready')
      })
      .catch((reason: unknown) => {
        if (!active) return
        setError(errorMessage(reason))
        setStatus('error')
      })
    return () => { active = false }
  }, [selectedClassKey, selectedClass, reloadVersion])

  useEffect(() => {
    if (!selectedClass || !periodId || !attendanceDate) {
      setRoster([])
      return
    }
    let active = true
    setStatus('loading')
    setError('')
    setNotice('')
    setConfirming(false)
    void getAttendanceRoster(
      selectedClass.assignment.academic_class_id,
      periodId,
      attendanceDate,
    )
      .then((loaded) => {
        if (!active) return
        setRoster(loaded)
        setDrafts(Object.fromEntries(loaded
          .filter((row) => row.status === null)
          .map((row) => [row.student_id, { status: 'PRESENT' as const, justified: false }])))
        setStatus('ready')
      })
      .catch((reason: unknown) => {
        if (!active) return
        setError(errorMessage(reason))
        setStatus('error')
      })
    return () => { active = false }
  }, [selectedClassKey, periodId, attendanceDate, reloadVersion, selectedClass])

  async function confirmAttendance() {
    if (!selectedClass || !periodId || saving) return
    const unmarked = roster.filter((row) => row.status === null)
    if (unmarked.length === 0) return

    setSaving(true)
    setError('')
    setNotice('')
    try {
      await recordClassAttendance({
        academic_class_id: selectedClass.assignment.academic_class_id,
        academic_year_id: selectedClass.assignment.academic_year_id,
        academic_period_id: periodId,
        attendance_date: attendanceDate,
        entries: unmarked.map((row) => ({
          student_id: row.student_id,
          status: drafts[row.student_id]?.status ?? 'PRESENT',
          justified: drafts[row.student_id]?.justified ?? false,
        })),
      })
      setNotice(`Appel enregistré pour ${unmarked.length} élève${unmarked.length === 1 ? '' : 's'}.`)
      setConfirming(false)
      const refreshed = await getAttendanceRoster(
        selectedClass.assignment.academic_class_id,
        periodId,
        attendanceDate,
      )
      setRoster(refreshed)
      setDrafts(Object.fromEntries(refreshed
        .filter((row) => row.status === null)
        .map((row) => [row.student_id, { status: 'PRESENT' as const, justified: false }])))
    } catch (reason) {
      setError(errorMessage(reason))
    } finally {
      setSaving(false)
    }
  }

  if (choices.length === 0) return null

  const unmarkedCount = roster.filter((row) => row.status === null).length

  return (
    <section className="teacher-portal__attendance" aria-labelledby="teacher-attendance-title" aria-busy={status === 'loading' || saving}>
      <div>
        <p className="teacher-portal__eyebrow">Vie scolaire</p>
        <h2 id="teacher-attendance-title">Faire l’appel</h2>
        <p>Choisissez votre classe, vérifiez les présents et signalez les absences ou retards.</p>
      </div>

      <div className="teacher-portal__attendance-filters">
        <label>
          Classe
          <select value={selectedClassKey} onChange={(event) => setSelectedClassKey(event.target.value)}>
            {choices.map((choice) => <option key={choice.key} value={choice.key}>{choice.label}</option>)}
          </select>
        </label>
        <label>
          Période
          <select value={periodId} onChange={(event) => setPeriodId(event.target.value)} disabled={periods.length === 0}>
            {periods.map((period) => <option key={period.id} value={period.id}>{period.name}</option>)}
          </select>
        </label>
        <label>
          Date de l’appel
          <input type="date" value={attendanceDate} onChange={(event) => setAttendanceDate(event.target.value)} />
        </label>
      </div>

      {status === 'loading' ? <p role="status" aria-live="polite">Chargement de l’appel…</p> : null}
      {status === 'error' ? (
        <div role="alert">
          <p>{error}</p>
          <button type="button" onClick={() => setReloadVersion((version) => version + 1)}>Réessayer</button>
        </div>
      ) : null}
      {status === 'ready' && periods.length === 0 ? <p role="status">Aucune période active n’est disponible pour cette classe.</p> : null}
      {status === 'ready' && periods.length > 0 && roster.length === 0 ? <p role="status">Aucun élève actif n’est inscrit dans cette classe pour cette date.</p> : null}

      {status === 'ready' && roster.length > 0 ? (
        <>
          <p>{roster.length} élève{roster.length === 1 ? '' : 's'} · {unmarkedCount} à relever</p>
          {unmarkedCount < roster.length ? <p>Les lignes déjà enregistrées sont verrouillées. Demandez à la direction de corriger un relevé existant.</p> : null}
          <div className="teacher-portal__attendance-list">
            {roster.map((student) => (
              <div className="teacher-portal__attendance-row" key={student.student_id}>
                <div>
                  <strong>{student.last_name} {student.first_name}</strong>
                  <span>{student.status ? `Déjà relevé : ${statusLabel(student.status)}` : 'À relever'}</span>
                </div>
                {student.status ? (
                  <span className="teacher-portal__attendance-locked">Enregistré</span>
                ) : (
                  <div className="teacher-portal__attendance-entry">
                    <label>
                      Présence de {student.first_name} {student.last_name}
                      <select
                        value={drafts[student.student_id]?.status ?? 'PRESENT'}
                        onChange={(event) => setDrafts((current) => ({
                          ...current,
                          [student.student_id]: {
                            status: event.target.value as AttendanceStatus,
                            justified: event.target.value === 'ABSENT' ? current[student.student_id]?.justified ?? false : false,
                          },
                        }))}
                      >
                        <option value="PRESENT">Présent</option>
                        <option value="ABSENT">Absent</option>
                        <option value="LATE">En retard</option>
                      </select>
                    </label>
                    {drafts[student.student_id]?.status === 'ABSENT' ? (
                      <label className="teacher-portal__attendance-justified">
                        <input
                          type="checkbox"
                          checked={drafts[student.student_id]?.justified ?? false}
                          onChange={(event) => setDrafts((current) => ({
                            ...current,
                            [student.student_id]: {
                              status: current[student.student_id]?.status ?? 'ABSENT',
                              justified: event.target.checked,
                            },
                          }))}
                        />
                        Absence justifiée
                      </label>
                    ) : null}
                  </div>
                )}
              </div>
            ))}
          </div>

          {unmarkedCount > 0 ? (
            <div className="teacher-portal__attendance-submit">
              {confirming ? (
                <div className="teacher-portal__attendance-confirm" role="group" aria-label="Confirmer l’appel">
                  <p>Confirmer le pointage de {unmarkedCount} élève{unmarkedCount === 1 ? '' : 's'} pour le {new Date(`${attendanceDate}T12:00:00`).toLocaleDateString('fr-FR')} ?</p>
                  <button type="button" disabled={saving} onClick={() => void confirmAttendance()}>
                    {saving ? 'Enregistrement…' : 'Confirmer l’appel'}
                  </button>
                  <button type="button" disabled={saving} onClick={() => setConfirming(false)}>Revoir la liste</button>
                </div>
              ) : (
                <button type="button" onClick={() => setConfirming(true)}>Vérifier et enregistrer l’appel</button>
              )}
            </div>
          ) : null}
        </>
      ) : null}
      {notice ? <p role="status" aria-live="polite">{notice}</p> : null}
    </section>
  )
}
