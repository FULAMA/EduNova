import { useEffect, useState, type FormEvent } from 'react'

import { ApiError } from '../../shared/api/client'
import { addTeacherDraftResult, getTeacherPeriods, getTeacherWorkList, type TeacherAssignment, type TeacherPeriod, type TeacherWorkList } from './teacher-portal.service'

type Props = { assignment: TeacherAssignment }

export function TeacherClassWorkPanel({ assignment }: Props) {
  const [open, setOpen] = useState(false)
  const [periods, setPeriods] = useState<TeacherPeriod[]>([])
  const [periodId, setPeriodId] = useState('')
  const [work, setWork] = useState<TeacherWorkList | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [busyStudent, setBusyStudent] = useState('')
  const [messages, setMessages] = useState<Record<string, string>>({})

  useEffect(() => {
    if (!open) return
    let active = true
    void getTeacherPeriods(assignment.academic_year_id)
      .then((rows) => { if (active) { setPeriods(rows); setPeriodId(rows[0]?.id ?? '') } })
      .catch(() => { if (active) setError('Les périodes ne sont pas disponibles pour cette affectation.') })
    return () => { active = false }
  }, [open, assignment.academic_year_id])

  useEffect(() => {
    if (!periodId || !open) return
    let active = true
    setLoading(true)
    setError('')
    void getTeacherWorkList(assignment.academic_class_id, assignment.subject_id, periodId)
      .then((result) => { if (active) setWork(result) })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof ApiError && reason.status === 403
          ? 'Cette affectation n’autorise pas la consultation de cette classe ou matière.'
          : 'Le carnet de classe est temporairement indisponible.')
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [assignment.academic_class_id, assignment.subject_id, open, periodId])

  async function submit(studentId: string, event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const average = Number(form.get('average'))
    setBusyStudent(studentId)
    setMessages((current) => ({ ...current, [studentId]: '' }))
    try {
      await addTeacherDraftResult(assignment.academic_class_id, studentId, periodId, assignment.subject_id, average)
      setMessages((current) => ({ ...current, [studentId]: 'Note enregistrée en brouillon. Elle reste à valider par l’établissement.' }))
      const result = await getTeacherWorkList(assignment.academic_class_id, assignment.subject_id, periodId)
      setWork(result)
    } catch (reason) {
      setMessages((current) => ({ ...current, [studentId]: reason instanceof ApiError && reason.status === 409
        ? reason.message
        : 'La note n’a pas pu être enregistrée.' }))
    } finally {
      setBusyStudent('')
    }
  }

  return (
    <div className="teacher-workbench">
      <button type="button" className="teacher-workbench__toggle" aria-expanded={open} onClick={() => setOpen((value) => !value)}>
        {open ? 'Fermer le carnet de classe' : 'Ouvrir le carnet de classe'}
      </button>
      {open ? <div className="teacher-workbench__content">
        {periods.length > 0 ? <label className="teacher-workbench__field">Période
          <select value={periodId} onChange={(event) => setPeriodId(event.target.value)}>
            {periods.map((period) => <option key={period.id} value={period.id}>{period.name}</option>)}
          </select>
        </label> : null}
        {loading ? <p role="status" aria-busy="true">Chargement des élèves…</p> : null}
        {error ? <p role="alert">{error}</p> : null}
        {!loading && !error && periods.length === 0 ? <p role="status">Aucune période disponible pour cette année.</p> : null}
        {work ? <>
          <p className="teacher-workbench__scope">{work.class_label} · {work.subject_label} · {work.period_label}</p>
          {work.items.length === 0 ? <p role="status">Aucun élève n’est affecté à cette classe pour cette année.</p> : null}
          <ul className="teacher-workbench__students">
            {work.items.map((item) => <li key={item.student_id}>
              <div><strong>{item.first_name} {item.last_name}</strong><span>{!item.has_record ? 'Dossier à créer par l’administration' : item.record_status === 'VALIDATED' ? 'Dossier validé · saisie fermée' : `Dossier brouillon · v${item.record_version}`}</span></div>
              {item.has_record && item.record_status === 'DRAFT' ? <form onSubmit={(event) => void submit(item.student_id, event)}>
                <label htmlFor={`teacher-grade-${item.student_id}`}>Note /20</label>
                <input id={`teacher-grade-${item.student_id}`} name="average" type="number" min="0" max="20" step="0.01" required />
                <button type="submit" disabled={busyStudent === item.student_id}>{busyStudent === item.student_id ? 'Enregistrement…' : 'Enregistrer en brouillon'}</button>
              </form> : null}
              {messages[item.student_id] ? <p role={messages[item.student_id].startsWith('Note') ? 'status' : 'alert'}>{messages[item.student_id]}</p> : null}
            </li>)}
          </ul>
        </> : null}
      </div> : null}
    </div>
  )
}
