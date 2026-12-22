import { useEffect, useState, type FormEvent } from 'react'

import { ApiError } from '../../shared/api/client'
import { listAcademicOptions, listClassOptions, type AcademicClass, type AcademicOption } from '../classes/classes.service'
import { getAnnualReview, prepareAnnualReview, validateAnnualReview, type AnnualDecision, type AnnualReviewOptions } from './annualReview.service'
import { promoteStudent, type AcademicYear, type StudentAssignment } from './enrollment.service'

const decisionLabels: Record<AnnualDecision, string> = {
  ADMITTED: 'Admis', CONDITIONAL: 'Conditionnel', FAILED: 'Non admis',
}

function message(error: unknown) {
  return error instanceof ApiError ? error.message : 'Cette opération ne peut pas être effectuée pour le moment.'
}

export function AnnualPromotionPanel({ studentId, assignments, years, classes, onPromoted }: {
  studentId: string
  assignments: StudentAssignment[]
  years: AcademicYear[]
  classes: AcademicClass[]
  onPromoted: () => Promise<void>
}) {
  const sources = assignments.filter((item) => item.status === 'ACTIVE'
    && years.some((year) => year.id === item.academic_year_id && year.status === 'CLOSED'))
  const [selectedSource, setSelectedSource] = useState('')
  const source = sources.find((item) => item.id === selectedSource) ?? sources[0]
  const sourceYear = years.find((year) => year.id === source?.academic_year_id)
  const sourceYearId = source?.academic_year_id ?? ''
  const [loaded, setLoaded] = useState<{ key: string; value: AnnualReviewOptions }>()
  const [calendarId, setCalendarId] = useState('')
  const [decision, setDecision] = useState<AnnualDecision | ''>('')
  const [reason, setReason] = useState('')
  const [targetYearId, setTargetYearId] = useState('')
  const [targetClassId, setTargetClassId] = useState('')
  const [targetOptionId, setTargetOptionId] = useState('')
  const [targetOptions, setTargetOptions] = useState<AcademicOption[]>([])
  const [optionsLoading, setOptionsLoading] = useState(false)
  const [optionsError, setOptionsError] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const key = studentId + ':' + sourceYearId
  const options = loaded?.key === key ? loaded.value : undefined
  const review = options?.review
  const calendar = options?.calendars.some((item) => item.id === calendarId)
    ? calendarId : options?.calendars[0]?.id ?? ''
  const targets = years.filter((year) => year.status === 'ACTIVE' && sourceYear && year.start_date > sourceYear.start_date)
  const targetYear = targets.find((year) => year.id === targetYearId)?.id ?? targets[0]?.id ?? ''
  const targetClass = classes.some((item) => item.active && item.id === targetClassId)
    ? targetClassId : classes.find((item) => item.active)?.id ?? ''
  const selectedTargetOption = targetOptions.find((item) => item.id === targetOptionId)?.id ?? ''

  useEffect(() => {
    let current = true
    setTargetOptionId('')
    setTargetOptions([])
    setOptionsError('')
    if (!targetClass) return () => { current = false }
    setOptionsLoading(true)
    void Promise.all([listClassOptions(targetClass), listAcademicOptions()]).then(([bindings, options]) => {
      if (!current) return
      const enabledIds = new Set(bindings.filter((item) => item.active).map((item) => item.academic_option_id))
      setTargetOptions(options.filter((item) => item.active && enabledIds.has(item.id)))
    }).catch((reason: unknown) => {
      if (current) setOptionsError(message(reason))
    }).finally(() => {
      if (current) setOptionsLoading(false)
    })
    return () => { current = false }
  }, [targetClass])

  useEffect(() => {
    let current = true
    if (!sourceYearId) return () => { current = false }
    void getAnnualReview(studentId, sourceYearId).then((value) => {
      if (current) setLoaded({ key, value })
    }).catch((error: unknown) => {
      if (current) setError(message(error))
    })
    return () => { current = false }
  }, [key, sourceYearId, studentId])

  const updateReview = async (operation: () => Promise<NonNullable<AnnualReviewOptions['review']>>) => {
    setBusy(true)
    setError('')
    try {
      const next = await operation()
      setLoaded((previous) => previous?.key === key
        ? { key, value: { ...previous.value, review: next } } : previous)
      setDecision('')
      setReason('')
    } catch (error) {
      setError(message(error))
    } finally {
      setBusy(false)
    }
  }

  const prepare = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!decision || !calendar || !reason.trim() || busy) return
    void updateReview(() => prepareAnnualReview({
      student_id: studentId, academic_year_id: sourceYearId,
      academic_calendar_id: calendar, decision, reason: reason.trim(),
    }))
  }

  const promote = async () => {
    if (!source || !review || review.status !== 'VALIDATED' || review.decision !== 'ADMITTED'
      || !targetYear || !targetClass || busy) return
    setBusy(true)
    setError('')
    try {
      await promoteStudent({
        source_assignment_id: source.id, annual_review_id: review.id,
        target_year_id: targetYear, target_class_id: targetClass,
        target_option_id: selectedTargetOption || null,
      })
      await onPromoted()
    } catch (error) {
      setError(message(error))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section aria-labelledby="promotion-title">
      <h3 id="promotion-title">Passage de classe</h3>
      {!sources.length ? <p>Clôturez l’année source pour préparer une décision annuelle.</p> : <>
        <label>Affectation source
          <select value={source?.id ?? ''} disabled={busy} onChange={(event) => {
            setSelectedSource(event.target.value)
            setCalendarId('')
            setDecision('')
            setReason('')
            setError('')
          }}>
            {sources.map((item) => <option key={item.id} value={item.id}>
              {years.find((year) => year.id === item.academic_year_id)?.label} · {classes.find((c) => c.id === item.academic_class_id)?.name ?? item.academic_class_id}
            </option>)}
          </select>
        </label>
        {!options && !error ? <p role="status">Chargement de la décision annuelle…</p> : null}
        {options && !options.year_closed ? <p>L’année source doit être clôturée.</p> : null}
        {options?.year_closed && !options.calendars.length ? <p>Aucun calendrier n’est associé à cette année.</p> : null}
        {review ? <div>
          <p>Décision annuelle {review.revision} · {decisionLabels[review.decision]} · {review.status === 'VALIDATED' ? 'Validée' : 'À valider'}</p>
          <p>{review.reason}</p>
          {review.status === 'PREPARED' ? <button type="button" disabled={busy}
            onClick={() => void updateReview(() => validateAnnualReview(review.id))}>
            Valider la décision annuelle
          </button> : null}
        </div> : null}
        {options?.year_closed && options.calendars.length ? (
          <form onSubmit={prepare}>
            <p>La direction consigne la décision du conseil pour les dossiers validés de ce calendrier.</p>
            <label>Calendrier
              <select value={calendar} disabled={busy} onChange={(event) => setCalendarId(event.target.value)}>
                {options.calendars.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
              </select>
            </label>
            <label>Décision du conseil
              <select required value={decision} disabled={busy} onChange={(event) => setDecision(event.target.value as AnnualDecision | '')}>
                <option value="">Choisir une décision</option>
                {Object.entries(decisionLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </label>
            <label>Motif
              <textarea required maxLength={1000} value={reason} disabled={busy} onChange={(event) => setReason(event.target.value)} />
            </label>
            <button type="submit" disabled={busy || !decision || !reason.trim()}>Préparer la décision annuelle</button>
          </form>
        ) : null}
        {review?.status === 'VALIDATED' && review.decision === 'ADMITTED' ? <div>
          <label>Année cible
            <select value={targetYear} disabled={busy} onChange={(event) => setTargetYearId(event.target.value)}>
              {!targets.length ? <option value="">Aucune année active ultérieure</option> : null}
              {targets.map((year) => <option key={year.id} value={year.id}>{year.label}</option>)}
            </select>
          </label>
          <label>Classe cible
            <select required value={targetClass} disabled={busy} onChange={(event) => {
              setTargetClassId(event.target.value)
              setTargetOptionId('')
            }}>
              <option value="">Choisir une classe</option>
              {classes.filter((item) => item.active).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select>
          </label>
          {optionsLoading ? <p role="status">Vérification des options de la classe…</p> : null}
          {optionsError ? <p role="alert">{optionsError} La promotion reste bloquée tant que les options ne peuvent pas être vérifiées.</p> : null}
          {!optionsLoading && targetOptions.length > 0 ? (
            <label>Option scolaire
              <select required value={selectedTargetOption} disabled={busy} onChange={(event) => setTargetOptionId(event.target.value)}>
                <option value="">Choisir l’option de l’année cible</option>
                {targetOptions.map((option) => <option key={option.id} value={option.id}>{option.name}</option>)}
              </select>
            </label>
          ) : null}
          <button type="button" disabled={busy || optionsLoading || Boolean(optionsError) || !targetYear || !targetClass || (targetOptions.length > 0 && !selectedTargetOption)} onClick={() => void promote()}>
            Confirmer le passage
          </button>
        </div> : null}
      </>}
      {error ? <p role="alert">{error}</p> : null}
    </section>
  )
}
