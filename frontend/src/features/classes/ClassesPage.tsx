import { useCallback, useContext, useEffect, useState } from 'react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useForm, useWatch } from 'react-hook-form'
import { z } from 'zod'

import { ApiError } from '../../shared/api/client'
import { CurrentUserContext } from '../auth/components/current-user.context'
import { canManageClassSubjects } from '../auth/permissions'
import { listSubjects, type Subject } from '../academic-catalogues/academic-catalogue.service'
import {
  assignOptionToClass,
  assignSubjectToClass,
  createAcademicClass,
  createAcademicOption,
  listAcademicClasses,
  listAcademicOptions,
  listClassOptions,
  type AcademicClass,
  type AcademicOption,
  type ClassOption,
  type ClassSubject,
} from './classes.service'
import './ClassesPage.css'

const assignmentSchema = z.object({
  classId: z.string().min(1, 'Sélectionnez une classe.'),
  subjectId: z.string().min(1, 'Sélectionnez une matière.'),
  academicOptionId: z.string().optional(),
  coefficient: z.string()
    .min(1, 'Le coefficient est obligatoire.')
    .refine((value) => value.trim() !== '' && Number.isFinite(Number(value)), 'Saisissez un coefficient numérique valide.')
    .transform(Number)
    .pipe(z.number().finite('Le coefficient doit être un nombre fini.').positive('Le coefficient doit être strictement supérieur à zéro.')),
})

type AssignmentFormValues = z.input<typeof assignmentSchema>

function errorText(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 401) return 'Votre session a expiré. Reconnectez-vous.'
    if (error.status === 403) return 'Votre compte ne peut pas gérer les classes de cet établissement.'
    if (error.status === 404) return error.message || 'La ressource demandée est introuvable.'
    if (error.status === 409) return error.message || 'Cette configuration existe déjà.'
    if (error.status === 400) return error.message || 'La requête est invalide.'
    if (error.status === 0) return 'Le serveur API est inaccessible.'
  }
  return 'Une erreur est survenue lors de l’opération.'
}

export default function ClassesPage() {
  const currentUser = useContext(CurrentUserContext)
  const canManage = currentUser ? canManageClassSubjects(currentUser.role) : true

  const [classes, setClasses] = useState<AcademicClass[]>([])
  const [subjects, setSubjects] = useState<Subject[]>([])
  const [options, setOptions] = useState<AcademicOption[]>([])
  const [classOptions, setClassOptions] = useState<ClassOption[]>([])
  const [subjectClassOptions, setSubjectClassOptions] = useState<ClassOption[]>([])
  const [selectedOptionClassId, setSelectedOptionClassId] = useState('')
  const [className, setClassName] = useState('')
  const [optionName, setOptionName] = useState('')
  const [optionCode, setOptionCode] = useState('')
  const [selectedOptionId, setSelectedOptionId] = useState('')
  const [recentAssignments, setRecentAssignments] = useState<Array<ClassSubject & { className: string; subjectName: string; optionName?: string }>>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [loadError, setLoadError] = useState(false)
  const [notice, setNotice] = useState('')
  const [savingSetup, setSavingSetup] = useState(false)

  const { control, register, handleSubmit, setValue, reset, getValues, formState: { errors, isSubmitting } } = useForm<AssignmentFormValues, unknown, z.output<typeof assignmentSchema>>({
    resolver: zodResolver(assignmentSchema),
    defaultValues: { classId: '', subjectId: '', academicOptionId: '', coefficient: '1' },
  })
  const selectedClassId = useWatch({ control, name: 'classId', defaultValue: '' })
  const selectedSubjectId = useWatch({ control, name: 'subjectId', defaultValue: '' })

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      if (canManage) {
        const [loadedClasses, loadedSubjects, loadedOptions] = await Promise.all([
          listAcademicClasses(),
          listSubjects(),
          listAcademicOptions(),
        ])
        setClasses(loadedClasses)
        setSubjects(loadedSubjects)
        setOptions(loadedOptions)
        setSelectedOptionClassId((current) => current || loadedClasses[0]?.id || '')
        setSelectedOptionId((current) => current || loadedOptions[0]?.id || '')
        setLoadError(false)
        const firstSubject = loadedSubjects[0]
        const currentValues = getValues()
        reset({
          classId: currentValues.classId || loadedClasses[0]?.id || '',
          subjectId: currentValues.subjectId || firstSubject?.id || '',
          academicOptionId: currentValues.academicOptionId || '',
          coefficient: currentValues.coefficient === '1' && firstSubject?.coefficient ? String(firstSubject.coefficient) : currentValues.coefficient,
        })
      } else {
        const loadedClasses = await listAcademicClasses()
        setClasses(loadedClasses)
        setSubjects([])
        setOptions([])
        setLoadError(false)
      }
    } catch (reason) {
      setLoadError(true)
      setError(errorText(reason))
    } finally {
      setLoading(false)
    }
  }, [canManage, getValues, reset])

  useEffect(() => {
    void Promise.resolve().then(load)
  }, [load])

  useEffect(() => {
    if (!canManage || !selectedOptionClassId) return
    let cancelled = false
    void listClassOptions(selectedOptionClassId)
      .then((items) => {
        if (!cancelled) setClassOptions(items)
      })
      .catch((reason: unknown) => {
        if (!cancelled) setError(errorText(reason))
      })
    return () => { cancelled = true }
  }, [canManage, selectedOptionClassId])

  useEffect(() => {
    if (!canManage || !selectedClassId) return
    let cancelled = false
    void listClassOptions(selectedClassId)
      .then((items) => {
        if (!cancelled) setSubjectClassOptions(items.filter((item) => item.active))
      })
      .catch((reason: unknown) => {
        if (!cancelled) setError(errorText(reason))
      })
    return () => { cancelled = true }
  }, [canManage, selectedClassId])

  const handleCreateClass = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError('')
    setNotice('')
    setSavingSetup(true)
    try {
      const created = await createAcademicClass(className)
      setClassName('')
      setNotice('La classe « ' + created.name + ' » a été créée.')
      await load()
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setSavingSetup(false)
    }
  }

  const handleCreateOption = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError('')
    setNotice('')
    setSavingSetup(true)
    try {
      const created = await createAcademicOption(optionName, optionCode)
      setOptionName('')
      setOptionCode('')
      setSelectedOptionId(created.id)
      setNotice('L’option « ' + created.name + ' » a été créée.')
      await load()
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setSavingSetup(false)
    }
  }

  const handleAssignOption = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!selectedOptionClassId || !selectedOptionId) return
    setError('')
    setNotice('')
    setSavingSetup(true)
    try {
      await assignOptionToClass(selectedOptionClassId, selectedOptionId)
      const updated = await listClassOptions(selectedOptionClassId)
      setClassOptions(updated)
      const targetClass = classes.find((item) => item.id === selectedOptionClassId)
      const targetOption = options.find((item) => item.id === selectedOptionId)
      setNotice('L’option « ' + (targetOption?.name ?? selectedOptionId) + ' » est associée à « ' + (targetClass?.name ?? selectedOptionClassId) + ' ».')
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setSavingSetup(false)
    }
  }

  const handleAssignSubject = async ({ classId, subjectId, coefficient, academicOptionId }: z.output<typeof assignmentSchema>) => {
    setError('')
    setNotice('')
    try {
      const result = await assignSubjectToClass(classId, {
        subject_id: subjectId,
        coefficient,
        ...(academicOptionId ? { academic_option_id: academicOptionId } : {}),
      })
      const targetClass = classes.find((item) => item.id === classId)
      const targetSubject = subjects.find((item) => item.id === subjectId)
      const targetOption = options.find((item) => item.id === academicOptionId)
      const classNameLabel = targetClass?.name || classId
      const subjectName = targetSubject?.name || subjectId
      const optionName = targetOption?.name
      setRecentAssignments((previous) => [
        { ...result, className: classNameLabel, subjectName, optionName },
        ...previous,
      ])
      const optionScope = optionName ? ' pour l’option « ' + optionName + ' »' : ''
      setNotice('Matière « ' + subjectName + ' » assignée avec succès à la classe « ' + classNameLabel + ' »' + optionScope + '.')
    } catch (reason) {
      setError(errorText(reason))
    }
  }

  return (
    <main className="classes-page">
      <header className="classes-page__header">
        <p>Établissement</p>
        <h1>Classes et options</h1>
        <p>Configurez les classes, les options d’études et les matières de votre établissement.</p>
      </header>

      {loading ? <p role="status" aria-busy="true">Chargement des données…</p> : null}
      {error ? (
        <div role="alert">
          <p>{error}</p>
          <button type="button" onClick={() => void load()}>Réessayer</button>
        </div>
      ) : null}
      {notice ? <p role="status">{notice}</p> : null}

      <section className="classes-page__section" aria-labelledby="classes-list-title">
        <h2 id="classes-list-title">Liste des classes</h2>
        {!loading && !loadError && classes.length === 0 ? <p>Aucune classe n'est disponible.</p> : null}
        {!loading && classes.length > 0 ? (
          <div className="classes-page__table-scroll">
            <table className="classes-page__table">
              <thead><tr><th scope="col">Nom</th><th scope="col">État</th></tr></thead>
              <tbody>
                {classes.map((academicClass) => (
                  <tr key={academicClass.id}>
                    <td>{academicClass.name}</td>
                    <td>{academicClass.active ? 'Active' : 'Inactive'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>

      {canManage ? (
        <>
          <section className="classes-page__section" aria-labelledby="create-class-title">
            <h2 id="create-class-title">Créer une classe</h2>
            <form className="classes-page__form classes-page__form--setup" onSubmit={handleCreateClass}>
              <div className="classes-page__field">
                <label htmlFor="new-class-name">Nom de la classe</label>
                <input id="new-class-name" value={className} onChange={(event) => setClassName(event.target.value)} maxLength={80} required />
              </div>
              <button className="classes-page__submit" type="submit" disabled={savingSetup || !className.trim()}>
                {savingSetup ? 'Enregistrement…' : 'Créer la classe'}
              </button>
            </form>
          </section>

          <section className="classes-page__section" aria-labelledby="create-option-title">
            <h2 id="create-option-title">Créer une option d’études</h2>
            <form className="classes-page__form" onSubmit={handleCreateOption}>
              <div className="classes-page__field">
                <label htmlFor="new-option-name">Nom de l’option</label>
                <input id="new-option-name" value={optionName} onChange={(event) => setOptionName(event.target.value)} maxLength={100} required />
              </div>
              <div className="classes-page__field">
                <label htmlFor="new-option-code">Code</label>
                <input id="new-option-code" value={optionCode} onChange={(event) => setOptionCode(event.target.value.toUpperCase())} maxLength={20} pattern="[A-Z0-9_-]{2,20}" required />
              </div>
              <button className="classes-page__submit" type="submit" disabled={savingSetup || !optionName.trim() || !/^[A-Z0-9_-]{2,20}$/.test(optionCode)}>
                {savingSetup ? 'Enregistrement…' : 'Créer l’option'}
              </button>
            </form>
            {options.length > 0 ? (
              <ul className="classes-page__catalogue-list">
                {options.map((option) => <li key={option.id}>{option.name} <span>({option.code})</span></li>)}
              </ul>
            ) : <p>Aucune option configurée.</p>}
          </section>

          <section className="classes-page__section" aria-labelledby="assign-option-title">
            <h2 id="assign-option-title">Associer une option à une classe</h2>
            <form className="classes-page__form" onSubmit={handleAssignOption}>
              <div className="classes-page__field">
                <label htmlFor="option-assignment-class">Classe</label>
                <select id="option-assignment-class" value={selectedOptionClassId} onChange={(event) => setSelectedOptionClassId(event.target.value)} required>
                  <option value="">Sélectionnez une classe</option>
                  {classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                </select>
              </div>
              <div className="classes-page__field">
                <label htmlFor="option-assignment-option">Option</label>
                <select id="option-assignment-option" value={selectedOptionId} onChange={(event) => setSelectedOptionId(event.target.value)} required>
                  <option value="">Sélectionnez une option</option>
                  {options.filter((item) => item.active).map((item) => <option key={item.id} value={item.id}>{item.name} ({item.code})</option>)}
                </select>
              </div>
              <button className="classes-page__submit" type="submit" disabled={savingSetup || !selectedOptionClassId || !selectedOptionId}>
                Associer l’option
              </button>
            </form>
            {classOptions.length > 0 ? (
              <div className="classes-page__recent">
                <h3>Options associées à cette classe</h3>
                <ul>
                  {classOptions.map((item) => {
                    const option = options.find((candidate) => candidate.id === item.academic_option_id)
                    return <li key={item.id}>{option ? option.name + ' (' + option.code + ')' : 'Option inconnue'}</li>
                  })}
                </ul>
              </div>
            ) : null}
          </section>

          <section className="classes-page__section" aria-labelledby="assign-subject-title">
            <h2 id="assign-subject-title">Assigner une matière à une classe</h2>
            <form className="classes-page__form" onSubmit={handleSubmit(handleAssignSubject)} noValidate>
              <div className="classes-page__field">
                <label htmlFor="assignment-class">Classe</label>
                <select id="assignment-class" aria-invalid={Boolean(errors.classId)} aria-describedby={errors.classId ? 'assignment-class-error' : undefined}
                  {...register('classId', { onChange: () => {
                    setSubjectClassOptions([])
                    setValue('academicOptionId', '')
                  } })} disabled={isSubmitting || classes.length === 0}>
                  <option value="">Sélectionnez une classe</option>
                  {classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                </select>
                {errors.classId ? <p id="assignment-class-error">{errors.classId.message}</p> : null}
              </div>
              <div className="classes-page__field">
                <label htmlFor="assignment-subject">Matière</label>
                <select id="assignment-subject" aria-invalid={Boolean(errors.subjectId)} aria-describedby={errors.subjectId ? 'assignment-subject-error' : undefined}
                  {...register('subjectId', { onChange: (event) => {
                    const subject = subjects.find((item) => item.id === event.target.value)
                    if (subject?.coefficient) setValue('coefficient', String(subject.coefficient), { shouldValidate: true })
                  } })} disabled={isSubmitting || subjects.length === 0}>
                  <option value="">Sélectionnez une matière</option>
                  {subjects.map((item) => <option key={item.id} value={item.id}>{item.name} ({item.code})</option>)}
                </select>
                {errors.subjectId ? <p id="assignment-subject-error">{errors.subjectId.message}</p> : null}
              </div>
              {subjectClassOptions.length > 0 ? (
                <div className="classes-page__field">
                  <label htmlFor="assignment-option">Option d’études (facultatif)</label>
                  <select id="assignment-option" {...register('academicOptionId')} disabled={isSubmitting}>
                    <option value="">Matière commune à la classe</option>
                    {subjectClassOptions.map((item) => {
                      const option = options.find((candidate) => candidate.id === item.academic_option_id)
                      return option ? <option key={item.id} value={option.id}>{option.name} ({option.code})</option> : null
                    })}
                  </select>
                </div>
              ) : null}
              <div className="classes-page__field">
                <label htmlFor="assignment-coefficient">Coefficient</label>
                <input id="assignment-coefficient" type="number" step="any" aria-invalid={Boolean(errors.coefficient)}
                  aria-describedby={errors.coefficient ? 'assignment-coefficient-error' : undefined}
                  {...register('coefficient')} disabled={isSubmitting} />
                {errors.coefficient ? <p id="assignment-coefficient-error">{errors.coefficient.message}</p> : null}
              </div>
              <button className="classes-page__submit" type="submit"
                disabled={isSubmitting || !selectedClassId || !selectedSubjectId || classes.length === 0 || subjects.length === 0}>
                {isSubmitting ? 'Assignation en cours…' : 'Assigner la matière'}
              </button>
            </form>
            {recentAssignments.length > 0 ? (
              <div className="classes-page__recent">
                <h3>Assignations effectuées durant la session</h3>
                <ul>{recentAssignments.map((item) => <li key={item.id}>{item.subjectName} assignée à {item.className}{item.optionName ? ' — option ' + item.optionName : ''} (coeff. {item.coefficient})</li>)}</ul>
              </div>
            ) : null}
          </section>
        </>
      ) : (
        <section className="classes-page__section" aria-labelledby="assign-subject-title">
          <h2 id="assign-subject-title">Configuration des matières</h2>
          <p className="classes-page__info" role="note">La configuration des matières et l’affectation des coefficients sont réservées à l’administrateur de l’établissement.</p>
        </section>
      )}
    </main>
  )
}
