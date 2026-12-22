import { useCallback, useEffect, useMemo, useState } from 'react'

import { ApiError } from '../../shared/api/client'
import { listAcademicClasses, type AcademicClass } from '../classes/classes.service'
import { listAcademicPeriods, listSubjects, type AcademicPeriod, type Subject } from '../academic-catalogues/academic-catalogue.service'
import { listAcademicYears, type AcademicYear } from '../enrollments/enrollment.service'
import {
  consolidateAssessments,
  correctAssessmentGrade,
  listAssessmentGrades,
  listAssessmentsForReview,
  publishAssessment,
  requestAssessmentChanges,
  type Assessment,
  type AssessmentGradeReview,
} from './assessment.service'
import './AssessmentReviewPage.css'

function errorText(error: unknown) {
  return error instanceof ApiError ? error.message : 'Le service pédagogique est temporairement indisponible.'
}

const typeNames: Record<Assessment['assessment_type'], string> = {
  QUIZ: 'Interrogation', HOMEWORK: 'Devoir', TEST: 'Test', EXAM: 'Examen',
  ORAL: 'Oral', PRACTICAL: 'Pratique', PROJECT: 'Projet',
}

export default function AssessmentReviewPage() {
  const [years, setYears] = useState<AcademicYear[]>([])
  const [classes, setClasses] = useState<AcademicClass[]>([])
  const [subjects, setSubjects] = useState<Subject[]>([])
  const [periods, setPeriods] = useState<AcademicPeriod[]>([])
  const [yearId, setYearId] = useState('')
  const [classId, setClassId] = useState('')
  const [subjectId, setSubjectId] = useState('')
  const [periodId, setPeriodId] = useState('')
  const [assessments, setAssessments] = useState<Assessment[]>([])
  const [selected, setSelected] = useState<Assessment | null>(null)
  const [grades, setGrades] = useState<AssessmentGradeReview[]>([])
  const [correctionInputs, setCorrectionInputs] = useState<Record<string, { score: string; reason: string }>>({})
  const [changeNote, setChangeNote] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const loadReferences = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [yearRows, classRows, subjectRows, periodRows] = await Promise.all([
        listAcademicYears(), listAcademicClasses(), listSubjects(), listAcademicPeriods(),
      ])
      setYears(yearRows)
      setClasses(classRows)
      setSubjects(subjectRows)
      setPeriods(periodRows)
      setYearId((current) => yearRows.some((item) => item.id === current) ? current : yearRows.find((item) => item.status === 'ACTIVE')?.id ?? yearRows[0]?.id ?? '')
      setClassId((current) => classRows.some((item) => item.id === current && item.active) ? current : classRows.find((item) => item.active)?.id ?? '')
      setSubjectId((current) => subjectRows.some((item) => item.id === current && item.active) ? current : subjectRows.find((item) => item.active)?.id ?? '')
      setPeriodId((current) => periodRows.some((item) => item.id === current) ? current : '')
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void loadReferences() }, [loadReferences])

  const yearPeriods = useMemo(() => periods.filter((item) => item.academic_year_id === yearId), [periods, yearId])
  useEffect(() => {
    if (yearPeriods.length && !yearPeriods.some((item) => item.id === periodId)) setPeriodId(yearPeriods[0].id)
    if (!yearPeriods.length && periodId) setPeriodId('')
  }, [periodId, yearPeriods])

  const loadAssessments = useCallback(async () => {
    if (!yearId || !classId || !subjectId || !periodId) {
      setAssessments([])
      setSelected(null)
      setGrades([])
      return
    }
    setLoading(true)
    setError('')
    try {
      const rows = await listAssessmentsForReview({
        academic_class_id: classId, academic_year_id: yearId,
        subject_id: subjectId, academic_period_id: periodId,
      })
      setAssessments(rows)
      setSelected((current) => rows.find((item) => item.id === current?.id) ?? null)
    } catch (reason) {
      setAssessments([])
      setSelected(null)
      setError(errorText(reason))
    } finally {
      setLoading(false)
    }
  }, [classId, periodId, subjectId, yearId])

  useEffect(() => { void loadAssessments() }, [loadAssessments])

  const openAssessment = async (assessment: Assessment) => {
    setSelected(assessment)
    setBusy(true)
    setError('')
    try {
      const rows = await listAssessmentGrades(assessment.id)
      setGrades(rows)
      setCorrectionInputs(Object.fromEntries(rows.map((grade) => [grade.student_id, {
        score: String(grade.score), reason: '',
      }])))
      setChangeNote(assessment.review_note ?? '')
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setBusy(false)
    }
  }

  const correctPublishedGrade = async (grade: AssessmentGradeReview) => {
    if (!selected || selected.status !== 'PUBLISHED' || busy) return
    const input = correctionInputs[grade.student_id]
    const score = Number(input?.score)
    if (!input?.score.trim() || !Number.isFinite(score) || score < 0 || score > selected.maximum_score || !input.reason.trim()) {
      setError(`La note doit respecter le barème et le motif doit expliquer la correction de ${grade.first_name} ${grade.last_name}.`)
      return
    }
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await correctAssessmentGrade(selected.id, grade.student_id, {
        score, expected_version: grade.version, reason: input.reason.trim(),
      })
      const [updatedGrades, updatedAssessments] = await Promise.all([
        listAssessmentGrades(selected.id), listAssessmentsForReview({
          academic_class_id: classId, academic_year_id: yearId,
          subject_id: subjectId, academic_period_id: periodId,
        }),
      ])
      setGrades(updatedGrades)
      setAssessments(updatedAssessments)
      setSelected(updatedAssessments.find((item) => item.id === selected.id) ?? selected)
      setCorrectionInputs(Object.fromEntries(updatedGrades.map((item) => [item.student_id, {
        score: String(item.score), reason: '',
      }])))
      setNotice('Note corrigée avec un historique versionné. Relancez la consolidation avant toute validation du dossier.')
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setBusy(false)
    }
  }

  const review = async (action: 'publish' | 'return') => {
    if (!selected || busy) return
    if (action === 'return' && !changeNote.trim()) {
      setError('Expliquez à l’enseignant ce qui doit être corrigé.')
      return
    }
    setBusy(true)
    setError('')
    setNotice('')
    try {
      if (action === 'publish') await publishAssessment(selected.id, selected.version)
      else await requestAssessmentChanges(selected.id, selected.version, changeNote.trim())
      setNotice(action === 'publish' ? 'Évaluation publiée. La consolidation reste une étape distincte.' : 'Évaluation renvoyée à l’enseignant avec le motif indiqué.')
      setSelected(null)
      setGrades([])
      await loadAssessments()
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setBusy(false)
    }
  }

  const consolidate = async () => {
    if (!yearId || !classId || !subjectId || !periodId || busy) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const result = await consolidateAssessments({
        academic_class_id: classId, academic_year_id: yearId,
        subject_id: subjectId, academic_period_id: periodId,
      })
      setNotice(`${result.consolidated} dossier(s) mis à jour, ${result.unchanged} déjà à jour.`)
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setBusy(false)
    }
  }

  const submittedCount = assessments.filter((item) => item.review_status === 'SUBMITTED').length

  return (
    <main className="assessment-review" aria-labelledby="assessment-review-title" aria-busy={loading || busy}>
      <p className="assessment-review__eyebrow">Scolarité · Contrôle pédagogique</p>
      <h1 id="assessment-review-title">Vérifier les évaluations</h1>
      <p>Relisez les notes transmises par les enseignants, publiez les évaluations vérifiées, puis consolidez les résultats dans les dossiers académiques.</p>

      <section className="assessment-review__filters" aria-label="Choisir une classe et une période">
        <label>Année scolaire
          <select value={yearId} disabled={loading} onChange={(event) => setYearId(event.target.value)}>
            {years.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
          </select>
        </label>
        <label>Classe
          <select value={classId} disabled={loading} onChange={(event) => setClassId(event.target.value)}>
            {classes.filter((item) => item.active).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
        </label>
        <label>Matière
          <select value={subjectId} disabled={loading} onChange={(event) => setSubjectId(event.target.value)}>
            {subjects.filter((item) => item.active).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
        </label>
        <label>Période
          <select value={periodId} disabled={loading || yearPeriods.length === 0} onChange={(event) => setPeriodId(event.target.value)}>
            {yearPeriods.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
        </label>
      </section>

      {error ? <p className="assessment-review__error" role="alert">{error}</p> : null}
      {notice ? <p className="assessment-review__notice" role="status">{notice}</p> : null}
      {!loading && (!yearId || !classId || !subjectId || !periodId) ? <p role="status">Sélectionnez une année, une classe, une matière et une période configurées.</p> : null}
      {!loading && yearId && classId && subjectId && periodId && assessments.length === 0 ? <p role="status">Aucune évaluation enregistrée pour cette sélection.</p> : null}

      {assessments.length > 0 ? (
        <section className="assessment-review__workspace" aria-label="Évaluations de la période">
          <div className="assessment-review__list">
            <h2>Évaluations <span>{submittedCount} à vérifier</span></h2>
            {assessments.map((assessment) => (
              <article className="assessment-review__item" key={assessment.id}>
                <div>
                  <strong>{assessment.title}</strong>
                  <p>{typeNames[assessment.assessment_type]} · {assessment.grades_count} note(s)</p>
                </div>
                <span className={`assessment-review__status assessment-review__status--${assessment.review_status.toLowerCase()}`}>
                  {assessment.review_status === 'SUBMITTED' ? 'À vérifier' : assessment.review_status === 'APPROVED' ? 'Publiée' : assessment.review_status === 'CHANGES_REQUESTED' ? 'À corriger' : 'Brouillon'}
                </span>
                <button type="button" onClick={() => void openAssessment(assessment)}>{assessment.review_status === 'SUBMITTED' ? 'Vérifier' : 'Détails'}</button>
              </article>
            ))}
            <button className="assessment-review__consolidate" type="button" disabled={busy || !assessments.some((item) => ['PUBLISHED', 'CLOSED'].includes(item.status))} onClick={() => void consolidate()}>
              Consolider les évaluations publiées
            </button>
            <p>La consolidation met à jour les dossiers brouillons. Un dossier validé ou une note manuelle conflictuelle bloque l’opération avec un motif explicite.</p>
          </div>

          {selected ? (
            <section className="assessment-review__detail" aria-labelledby="assessment-review-detail-title">
              <h2 id="assessment-review-detail-title">{selected.title}</h2>
              <p>{typeNames[selected.assessment_type]} · Barème {selected.maximum_score} · Poids {selected.weight}</p>
              <ul>
                {grades.map((grade) => (
                  <li key={grade.id}>
                    <div className="assessment-review__grade-person">
                      <span><strong>{grade.last_name} {grade.first_name}</strong> · {grade.registration_number ?? 'Sans matricule'}</span>
                      {selected.status === 'PUBLISHED' ? (
                        <div className="assessment-review__grade-correction">
                          <label>Note / {selected.maximum_score}
                            <input type="number" min="0" max={selected.maximum_score} step="0.01"
                              value={correctionInputs[grade.student_id]?.score ?? String(grade.score)}
                              onChange={(event) => setCorrectionInputs((current) => ({
                                ...current, [grade.student_id]: {
                                  score: event.target.value,
                                  reason: current[grade.student_id]?.reason ?? '',
                                },
                              }))} />
                          </label>
                          <label>Motif obligatoire
                            <input maxLength={1000} value={correctionInputs[grade.student_id]?.reason ?? ''}
                              onChange={(event) => setCorrectionInputs((current) => ({
                                ...current, [grade.student_id]: {
                                  score: current[grade.student_id]?.score ?? String(grade.score),
                                  reason: event.target.value,
                                },
                              }))} />
                          </label>
                          <button type="button" className="assessment-review__secondary" disabled={busy}
                            onClick={() => void correctPublishedGrade(grade)}>Corriger après publication</button>
                        </div>
                      ) : null}
                    </div>
                    {selected.status !== 'PUBLISHED' ? <strong>{grade.score} / {selected.maximum_score}</strong> : null}
                  </li>
                ))}
              </ul>
              {grades.length === 0 ? <p>Aucune note n’est enregistrée.</p> : null}
              {selected.review_status === 'SUBMITTED' ? (
                <div className="assessment-review__actions">
                  <label>Motif si vous renvoyez l’évaluation
                    <textarea value={changeNote} maxLength={1000} onChange={(event) => setChangeNote(event.target.value)} />
                  </label>
                  <button type="button" className="assessment-review__secondary" disabled={busy || !changeNote.trim()} onClick={() => void review('return')}>Demander une correction</button>
                  <button type="button" disabled={busy || grades.length === 0} onClick={() => void review('publish')}>Publier les notes</button>
                </div>
              ) : null}
              <button type="button" className="assessment-review__close" onClick={() => setSelected(null)}>Fermer les détails</button>
            </section>
          ) : null}
        </section>
      ) : null}
    </main>
  )
}
