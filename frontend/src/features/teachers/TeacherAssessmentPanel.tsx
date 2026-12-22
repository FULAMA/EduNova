import { useCallback, useEffect, useState, type FormEvent } from 'react'

import { ApiError } from '../../shared/api/client'
import type { TeacherAssignment, TeacherGradePeriod, TeacherRosterStudent } from './teacher-portal.service'
import {
  correctAssessmentGrade,
  createAssessment,
  listAssessmentGrades,
  listAssessmentPeriods,
  listAssessments,
  listAssessmentRoster,
  recordAssessmentGrade,
  submitAssessment,
  type Assessment,
  type AssessmentGrade,
  type AssessmentType,
} from './assessment.service'

type Props = { assignment: TeacherAssignment; onClose: () => void }
type EditableGrade = { score: string; reason: string }

const typeLabels: Record<AssessmentType, string> = {
  QUIZ: 'Interrogation', HOMEWORK: 'Devoir', TEST: 'Test', EXAM: 'Examen',
  ORAL: 'Oral', PRACTICAL: 'Pratique', PROJECT: 'Projet',
}

function errorMessage(error: unknown) {
  return error instanceof ApiError ? error.message : 'Le service des évaluations est temporairement indisponible.'
}

export default function TeacherAssessmentPanel({ assignment, onClose }: Props) {
  const [periods, setPeriods] = useState<TeacherGradePeriod[]>([])
  const [periodId, setPeriodId] = useState('')
  const [roster, setRoster] = useState<TeacherRosterStudent[]>([])
  const [assessments, setAssessments] = useState<Assessment[]>([])
  const [selectedAssessment, setSelectedAssessment] = useState<Assessment | null>(null)
  const [grades, setGrades] = useState<Record<string, AssessmentGrade>>({})
  const [edits, setEdits] = useState<Record<string, EditableGrade>>({})
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [title, setTitle] = useState('')
  const [type, setType] = useState<AssessmentType>('TEST')
  const [date, setDate] = useState('')
  const [maximum, setMaximum] = useState('20')
  const [weight, setWeight] = useState('1')

  const refresh = useCallback(async (nextPeriodId: string, retainSelection = false) => {
    setLoading(true)
    setError('')
    try {
      const [rows, students] = await Promise.all([
        listAssessments(assignment, nextPeriodId),
        listAssessmentRoster(assignment),
      ])
      setAssessments(rows)
      setRoster(students)
      setSelectedAssessment((current) => retainSelection
        ? rows.find((item) => item.id === current?.id) ?? null
        : null)
    } catch (reason) {
      setError(errorMessage(reason))
    } finally {
      setLoading(false)
    }
  }, [assignment])

  useEffect(() => {
    let current = true
    setLoading(true)
    void listAssessmentPeriods(assignment).then((rows) => {
      if (!current) return
      setPeriods(rows)
      const first = rows[0]
      if (first) {
        setPeriodId(first.id)
        setDate(first.start_date)
        void refresh(first.id)
      } else {
        setLoading(false)
      }
    }).catch((reason: unknown) => {
      if (current) { setError(errorMessage(reason)); setLoading(false) }
    })
    return () => { current = false }
  }, [assignment, refresh])

  const openAssessment = async (assessment: Assessment) => {
    setSelectedAssessment(assessment)
    setBusy(true)
    setError('')
    try {
      const rows = await listAssessmentGrades(assessment.id)
      const nextGrades = Object.fromEntries(rows.map((grade) => [grade.student_id, grade]))
      setGrades(nextGrades)
      setEdits(Object.fromEntries(rows.map((grade) => [grade.student_id, {
        score: String(grade.score), reason: '',
      }])))
    } catch (reason) {
      setError(errorMessage(reason))
    } finally {
      setBusy(false)
    }
  }

  const create = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const period = periods.find((item) => item.id === periodId)
    if (!period) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const created = await createAssessment(assignment, {
        academic_period_id: periodId, title: title.trim(), assessment_type: type,
        assessment_date: date, maximum_score: Number(maximum), weight: Number(weight),
      })
      setTitle('')
      setNotice('Évaluation créée. Saisissez les notes avant de la soumettre à la direction.')
      await refresh(periodId)
      const refreshed = await listAssessments(assignment, periodId)
      setAssessments(refreshed)
      const selected = refreshed.find((item) => item.id === created.id)
      if (selected) await openAssessment(selected)
    } catch (reason) {
      setError(errorMessage(reason))
    } finally {
      setBusy(false)
    }
  }

  const saveGrade = async (student: TeacherRosterStudent) => {
    if (!selectedAssessment) return
    const edit = edits[student.id]
    const score = Number(edit?.score)
    if (!edit?.score.trim() || !Number.isFinite(score) || score < 0 || score > selectedAssessment.maximum_score) {
      setError(`La note de ${student.last_name} doit être comprise entre 0 et ${selectedAssessment.maximum_score}.`)
      return
    }
    const prior = grades[student.id]
    if (prior && !edit.reason.trim()) {
      setError(`Indiquez le motif de correction de la note de ${student.last_name}.`)
      return
    }
    setBusy(true)
    setError('')
    setNotice('')
    try {
      if (prior) {
        await correctAssessmentGrade(selectedAssessment.id, student.id, {
          score, expected_version: prior.version, reason: edit.reason.trim(),
        })
      } else {
        await recordAssessmentGrade(selectedAssessment.id, student.id, score)
      }
      const [nextAssessments, nextGrades] = await Promise.all([
        listAssessments(assignment, periodId),
        listAssessmentGrades(selectedAssessment.id),
      ])
      setAssessments(nextAssessments)
      setSelectedAssessment(nextAssessments.find((item) => item.id === selectedAssessment.id) ?? selectedAssessment)
      setGrades(Object.fromEntries(nextGrades.map((grade) => [grade.student_id, grade])))
      setEdits(Object.fromEntries(nextGrades.map((grade) => [grade.student_id, {
        score: String(grade.score), reason: '',
      }])))
      setNotice(`Note ${prior ? 'corrigée' : 'enregistrée'} pour ${student.first_name} ${student.last_name}.`)
    } catch (reason) {
      setError(errorMessage(reason))
    } finally {
      setBusy(false)
    }
  }

  const submit = async () => {
    if (!selectedAssessment || selectedAssessment.grades_count === 0) return
    setBusy(true)
    setError('')
    try {
      await submitAssessment(selectedAssessment.id)
      await refresh(periodId)
      setSelectedAssessment(null)
      setNotice('Résultats transmis à la direction pour vérification.')
    } catch (reason) {
      setError(errorMessage(reason))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="teacher-assessments" aria-labelledby="teacher-assessments-title" aria-busy={loading || busy}>
      <header className="teacher-assessments__header">
        <div>
          <p className="teacher-portal__eyebrow">Parcours principal · notes individuelles</p>
          <h2 id="teacher-assessments-title">Évaluations · {assignment.subject_label} · {assignment.academic_class_label}</h2>
          <p>Créez une évaluation, saisissez les notes des élèves, puis transmettez-la à la direction.</p>
        </div>
        <button type="button" className="teacher-assessments__secondary" onClick={onClose}>Fermer</button>
      </header>
      {periods.length === 0 && !loading ? <p role="status">Aucune période active n’est disponible pour cette année.</p> : null}
      {periods.length > 0 ? (
        <label className="teacher-assessments__field">Période
          <select value={periodId} disabled={busy} onChange={(event) => {
            setPeriodId(event.target.value)
            setSelectedAssessment(null)
            void refresh(event.target.value)
          }}>
            {periods.map((period) => <option key={period.id} value={period.id}>{period.name}</option>)}
          </select>
        </label>
      ) : null}
      {loading ? <p role="status" aria-live="polite">Chargement des évaluations…</p> : null}
      {error ? <p className="teacher-assessments__error" role="alert">{error}</p> : null}
      {notice ? <p className="teacher-assessments__notice" role="status">{notice}</p> : null}
      {periodId && !selectedAssessment ? (
        <>
          <form className="teacher-assessments__create" onSubmit={(event) => void create(event)}>
            <h3>Créer une évaluation</h3>
            <label className="teacher-assessments__field">Titre
              <input required maxLength={160} value={title} onChange={(event) => setTitle(event.target.value)} placeholder="Ex. Interrogation sur les fractions" />
            </label>
            <div className="teacher-assessments__form-grid">
              <label className="teacher-assessments__field">Type
                <select value={type} onChange={(event) => setType(event.target.value as AssessmentType)}>
                  {Object.entries(typeLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                </select>
              </label>
              <label className="teacher-assessments__field">Date
                <input required type="date" min={periods.find((item) => item.id === periodId)?.start_date} max={periods.find((item) => item.id === periodId)?.end_date} value={date} onChange={(event) => setDate(event.target.value)} />
              </label>
              <label className="teacher-assessments__field">Barème
                <input required type="number" min="0.01" step="0.01" value={maximum} onChange={(event) => setMaximum(event.target.value)} />
              </label>
              <label className="teacher-assessments__field">Poids
                <input required type="number" min="0.01" step="0.01" value={weight} onChange={(event) => setWeight(event.target.value)} />
              </label>
            </div>
            <button type="submit" disabled={busy || !title.trim() || !date}>Créer l’évaluation</button>
          </form>
          <div className="teacher-assessments__list" aria-label="Évaluations de la période">
            <h3>Évaluations de la période</h3>
            {assessments.length === 0 ? <p>Aucune évaluation créée pour cette période.</p> : assessments.map((item) => (
              <article className="teacher-assessments__item" key={item.id}>
                <div>
                  <strong>{item.title}</strong>
                  <p>{typeLabels[item.assessment_type]} · {new Date(`${item.assessment_date}T12:00:00`).toLocaleDateString('fr-FR')} · {item.grades_count}/{roster.length} notes</p>
                </div>
                <span className={`teacher-assessments__status teacher-assessments__status--${item.review_status.toLowerCase()}`}>
                  {item.review_status === 'DRAFT' ? 'Brouillon' : item.review_status === 'SUBMITTED' ? 'À vérifier' : item.review_status === 'APPROVED' ? 'Publiée' : 'À corriger'}
                </span>
                <button type="button" className="teacher-assessments__secondary" onClick={() => void openAssessment(item)}>
                  {item.status === 'DRAFT' ? 'Ouvrir' : 'Consulter'}
                </button>
              </article>
            ))}
          </div>
        </>
      ) : null}
      {selectedAssessment ? (
        <section className="teacher-assessments__gradebook" aria-labelledby="assessment-detail-title">
          <div className="teacher-assessments__detail-heading">
            <div>
              <h3 id="assessment-detail-title">{selectedAssessment.title}</h3>
              <p>Barème : {selectedAssessment.maximum_score} · Poids : {selectedAssessment.weight} · {selectedAssessment.grades_count}/{roster.length} notes saisies</p>
              {selectedAssessment.review_note ? <p role="status">Retour de la direction : {selectedAssessment.review_note}</p> : null}
            </div>
            <button type="button" className="teacher-assessments__secondary" onClick={() => setSelectedAssessment(null)}>Retour aux évaluations</button>
          </div>
          {roster.length === 0 ? <p>Aucun élève actif n’est affecté à cette classe.</p> : roster.map((student) => {
            const grade = grades[student.id]
            const edit = edits[student.id] ?? { score: '', reason: '' }
            const editable = selectedAssessment.status === 'DRAFT' && selectedAssessment.review_status !== 'SUBMITTED'
            return (
              <article className="teacher-assessments__grade-row" key={student.id}>
                <div className="teacher-assessments__student">
                  <strong>{student.last_name} {student.first_name}</strong>
                  <span>{student.registration_number ?? 'Matricule non renseigné'}</span>
                </div>
                {editable ? (
                  <div className="teacher-assessments__grade-inputs">
                    <label>Note / {selectedAssessment.maximum_score}
                      <input type="number" min="0" max={selectedAssessment.maximum_score} step="0.01" value={edit.score}
                        onChange={(event) => setEdits((current) => ({ ...current, [student.id]: { ...edit, score: event.target.value } }))} />
                    </label>
                    {grade ? <label>Motif de correction
                      <input maxLength={1000} value={edit.reason} onChange={(event) => setEdits((current) => ({ ...current, [student.id]: { ...edit, reason: event.target.value } }))} placeholder="Obligatoire pour corriger" />
                    </label> : null}
                    <button type="button" disabled={busy || (grade !== undefined && !edit.reason.trim())} onClick={() => void saveGrade(student)}>
                      {grade ? 'Corriger' : 'Enregistrer'}
                    </button>
                  </div>
                ) : <p className="teacher-assessments__locked">{grade ? `Note publiée : ${grade.score} / ${selectedAssessment.maximum_score}` : 'Aucune note publiée'}</p>}
              </article>
            )
          })}
          {selectedAssessment.status === 'DRAFT' && selectedAssessment.review_status !== 'SUBMITTED' ? (
            <div className="teacher-assessments__submit">
              <p>Les notes manquantes sont autorisées, mais la direction verra combien d’élèves ont été évalués.</p>
              <button type="button" disabled={busy || selectedAssessment.grades_count === 0} onClick={() => void submit()}>
                Transmettre à la direction
              </button>
            </div>
          ) : null}
        </section>
      ) : null}
    </section>
  )
}
