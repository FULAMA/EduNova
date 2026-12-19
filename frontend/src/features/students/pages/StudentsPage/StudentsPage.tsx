import { useCallback, useEffect, useEffectEvent, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import type { FormEvent } from 'react'

import { ApiError } from '../../../../shared/api/client'
import { PageHeader } from '../../../../shared/components/PageHeader/PageHeader'
import { useCurrentUser } from '../../../auth/components/useCurrentUser'
import { canManageStudents } from '../../../auth/permissions'
import { StudentFilters } from '../../components/StudentFilters/StudentFilters'
import type { StudentFiltersValue } from '../../components/StudentFilters/StudentFilters.types'
import { StudentTable } from '../../components/StudentTable/StudentTable'
import { StudentPersonalFields } from '../../components/StudentPersonalFields'
import { personalDetailsDraft } from '../../types/student-personal-details'
import { commitStudentImport, createStudent, listStudents, previewStudentImport, type StudentImportCommitResult, type StudentImportPreview } from '../../services/student.service'
import { describeStudentError } from '../../student.errors'
import { normalizeStudentSearch } from '../../student-presentation'
import type { Student } from '../../types/student.types'

import './StudentsPage.css'

const initialFilters: StudentFiltersValue = { search: '', status: 'all' }

function StudentsPage() {
  const user = useCurrentUser()
  const canCreate = canManageStudents(user.role)
  const [students, setStudents] = useState<Student[]>([])
  const [filters, setFilters] = useState(initialFilters)
  const [completed, setCompleted] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [email, setEmail] = useState('')
  const [phone, setPhone] = useState('')
  const [studentNumber, setStudentNumber] = useState('')
  const [personalDetails, setPersonalDetails] = useState(personalDetailsDraft)
  const canImport = user.role === 'ADMIN'
  const [importFileName, setImportFileName] = useState('')
  const [importPreview, setImportPreview] = useState<StudentImportPreview | null>(null)
  const [importResult, setImportResult] = useState<StudentImportCommitResult | null>(null)
  const [importError, setImportError] = useState('')
  const [importBusy, setImportBusy] = useState(false)
  const [confirmDuplicates, setConfirmDuplicates] = useState(false)
  const createPanelRef = useRef<HTMLDetailsElement>(null)

  function openCreateForm() {
    if (!createPanelRef.current) return
    createPanelRef.current.open = true
    createPanelRef.current.querySelector<HTMLInputElement>('input')?.focus()
  }

  const loadStudents = useCallback(async (isCurrent: () => boolean = () => true) => {
    try {
      setStudents(await listStudents())
    } catch (reason: unknown) {
      if (!isCurrent()) return
      if (reason instanceof ApiError && reason.status === 403) {
        setError('Votre compte ne peut pas consulter les élèves de cet établissement.')
      } else if (reason instanceof ApiError && reason.status === 401) {
        setError('Votre session a expiré. Veuillez vous reconnecter.')
      } else {
        setError('Impossible de charger les élèves pour le moment.')
      }
    } finally {
      if (isCurrent()) setCompleted(true)
    }
  }, [])

  const loadStudentsFromEffect = useEffectEvent(loadStudents)

  useEffect(() => {
    let active = true
    queueMicrotask(() => {
      if (active) void loadStudentsFromEffect(() => active)
    })
    return () => {
      active = false
    }
  }, [])

  const isLoading = !completed

  const filteredStudents = useMemo(() => {
    const terms = normalizeStudentSearch(filters.search).split(/\s+/).filter(Boolean)
    return students.filter((student) => {
      const searchable = normalizeStudentSearch([
        student.firstName, student.lastName, student.personalDetails?.post_name,
        student.id, student.studentNumber, student.email,
      ].filter(Boolean).join(' '))
      const matchesSearch = terms.every((term) => searchable.includes(term))
      const matchesStatus =
        filters.status === 'all' || student.status === filters.status
      return matchesSearch && matchesStatus
    })
  }, [filters, students])

  async function previewImport(file: File | undefined) {
    setImportPreview(null)
    setImportResult(null)
    setImportError('')
    setImportFileName(file?.name ?? '')
    setConfirmDuplicates(false)
    if (!file) return
    if (!file.name.toLowerCase().endsWith('.csv')) {
      setImportError('Sélectionnez un fichier CSV.')
      return
    }
    if (file.size > 2 * 1024 * 1024) {
      setImportError('Le fichier dépasse la limite de 2 Mo. Répartissez les élèves dans plusieurs fichiers.')
      return
    }
    setImportBusy(true)
    try {
      const content = await file.text()
      setImportPreview(await previewStudentImport(content))
    } catch (reason) {
      setImportError(describeStudentError(reason, 'Le fichier ne peut pas être analysé. Vérifiez son format et son contenu.'))
    } finally {
      setImportBusy(false)
    }
  }

  async function submitImport() {
    if (!importPreview || importPreview.valid_rows.length === 0 || importBusy) return
    const hasDuplicates = importPreview.valid_rows.some((row) => row.potential_duplicates.length > 0)
    if (hasDuplicates && !confirmDuplicates) return
    setImportBusy(true)
    setImportError('')
    try {
      const result = await commitStudentImport(importPreview.preview_id)
      setImportResult(result)
      setImportPreview(null)
      setConfirmDuplicates(false)
      setStudents(await listStudents())
    } catch (reason) {
      setImportError(describeStudentError(reason, 'L’import n’a pas pu être finalisé.'))
    } finally {
      setImportBusy(false)
    }
  }

  async function submitStudent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    setNotice(null)
    setSubmitting(true)
    try {
      const created = await createStudent({
        firstName: firstName.trim(),
        lastName: lastName.trim(),
        email: email.trim() || undefined,
        phone: phone.trim() || undefined,
        studentNumber: studentNumber.trim() || undefined,
        personalDetails,
      })
      setStudents((current) =>
        [...current, created].sort((left, right) =>
          `${left.lastName} ${left.firstName}`.localeCompare(
            `${right.lastName} ${right.firstName}`,
            'fr',
          ),
        ),
      )
      setFirstName('')
      setLastName('')
      setEmail('')
      setPhone('')
      setStudentNumber('')
      setPersonalDetails(personalDetailsDraft())
      const duplicateNames = created.potentialDuplicates?.map(
        (candidate) => `${candidate.firstName} ${candidate.lastName}`,
      )
      setNotice(duplicateNames?.length
        ? `${created.firstName} ${created.lastName} a été ajouté. Attention : un ou plusieurs dossiers portent le même nom (${duplicateNames.join(', ')}). Vérifiez manuellement les dossiers ; aucune fusion n'a été effectuée.`
        : `${created.firstName} ${created.lastName} a été ajouté.`)
    } catch (reason: unknown) {
      setFormError(describeStudentError(reason, 'Impossible de créer cet élève pour le moment.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="students-page">
      <PageHeader title="Élèves" eyebrow="Scolarité"
        description="Retrouvez les dossiers, créez une fiche et poursuivez les inscriptions."
        actions={!isLoading && !error ? (
          <p className="students-page__count">{filteredStudents.length} sur {students.length} élèves</p>
        ) : undefined} />

      {canCreate ? (
        <details className="students-page__create-panel" ref={createPanelRef}>
          <summary>Créer une fiche élève</summary>
          <p className="students-page__panel-help">Cette étape crée le dossier de base. L’inscription dans une classe et une année scolaire se fait ensuite dans le module Inscriptions.</p>
          <form className="students-page__form" onSubmit={(event) => void submitStudent(event)}>
          <h2>Informations de base</h2>
          <label>
            Prénom
            <input
              required
              value={firstName}
              onChange={(event) => setFirstName(event.target.value)}
              autoComplete="given-name"
            />
          </label>
          <label>
            Nom
            <input
              required
              value={lastName}
              onChange={(event) => setLastName(event.target.value)}
              autoComplete="family-name"
            />
          </label>
          <label>
            E-mail (optionnel)
            <input
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              autoComplete="email"
            />
          </label>
          <label>
            Matricule scolaire (facultatif)
            <input value={studentNumber} maxLength={50} onChange={(event) => setStudentNumber(event.target.value)} />
          </label>
          <label>
            Téléphone (facultatif)
            <input type="tel" value={phone} maxLength={40} onChange={(event) => setPhone(event.target.value)} autoComplete="tel" />
          </label>
          <StudentPersonalFields value={personalDetails} onChange={setPersonalDetails} prefix="create-student" />
          <div className="students-page__form-actions">
            <button type="submit" disabled={submitting}>
              {submitting ? 'Enregistrement…' : 'Créer l’élève'}
            </button>
          </div>
          {formError ? <p role="alert">{formError}</p> : null}
          {notice ? (
            <div className="students-page__next-step">
              <p role="status">{notice}</p>
              <Link to="/app/enrollments">Ouvrir les inscriptions</Link>
            </div>
          ) : null}
          </form>
        </details>
      ) : null}

      {canImport ? (
        <details className="students-page__import-panel">
          <summary>Importer plusieurs élèves (CSV)</summary>
          <section className="students-page__import" aria-labelledby="students-import-title">
          <div>
            <h2 id="students-import-title">Importer une liste d’élèves</h2>
            <p>Import CSV jusqu’à 2 000 lignes. Colonnes obligatoires first_name et last_name. Les champs du dossier sont facultatifs et les dates utilisent le format AAAA-MM-JJ.</p>
          </div>
          <label>Fichier CSV
            <input type="file" accept=".csv,text/csv" disabled={importBusy} onChange={(event) => void previewImport(event.target.files?.[0])} />
          </label>
          {importFileName ? <p className="students-page__import-file">Fichier : {importFileName}</p> : null}
          {importBusy ? <p role="status" aria-busy="true">Analyse ou import en cours…</p> : null}
          {importError ? <p role="alert">{importError}</p> : null}
          {importPreview ? (
            <div className="students-page__import-preview">
              <p role="status">{importPreview.total_lines} ligne(s) analysée(s) : {importPreview.valid_count} valide(s), {importPreview.error_count} en erreur.</p>
              {importPreview.valid_rows.some((row) => row.potential_duplicates.length > 0) ? (
                <>
                  <p role="alert">Des noms correspondent à des dossiers existants. Vérifiez les lignes concernées avant de continuer ; aucun dossier ne sera fusionné.</p>
                  <ul>{importPreview.valid_rows.filter((row) => row.potential_duplicates.length > 0).map((row) => (
                    <li key={row.line}>Ligne {row.line} — {row.values.first_name} {row.values.last_name} : {row.potential_duplicates.map((candidate) => `${candidate.first_name} ${candidate.last_name}`).join(', ')}</li>
                  ))}</ul>
                  <label className="students-page__import-confirm"><input type="checkbox" checked={confirmDuplicates} onChange={(event) => setConfirmDuplicates(event.target.checked)} /> J’ai vérifié ces doublons potentiels et confirme l’import des lignes valides.</label>
                </>
              ) : null}
              {importPreview.errors.length > 0 ? <ul>{importPreview.errors.slice(0, 20).map((row) => <li key={row.line}>Ligne {row.line} — {row.first_name} {row.last_name} : {row.errors.join(' ')}</li>)}</ul> : null}
              <button type="button" disabled={importBusy || importPreview.valid_count === 0 || (importPreview.valid_rows.some((row) => row.potential_duplicates.length > 0) && !confirmDuplicates)} onClick={() => void submitImport()}>
                Importer {importPreview.valid_count} élève(s) valide(s)
              </button>
            </div>
          ) : null}
          {importResult ? <p role="status">Import terminé : {importResult.created_count} créé(s), {importResult.failed_count} en échec.{importResult.failed.length ? ` Lignes en échec : ${importResult.failed.map((row) => `${row.line} (${row.error})`).join('; ')}` : ''}</p> : null}
          </section>
        </details>
      ) : null}

      {!isLoading && !error ? (
        <StudentFilters value={filters} onChange={setFilters} />
      ) : null}

      {isLoading ? (
        <div className="students-page__empty" aria-busy="true">
          <h2>Chargement des élèves...</h2>
          <p>Récupération des données de votre établissement.</p>
        </div>
      ) : error ? (
        <div className="students-page__empty" role="alert">
          <h2>Liste indisponible</h2>
          <p>{error}</p>
          <button type="button" onClick={() => {
            setCompleted(false)
            setError(null)
            void loadStudents()
          }}>
            Réessayer
          </button>
        </div>
      ) : filteredStudents.length > 0 ? (
        <StudentTable students={filteredStudents} />
      ) : (
        <div className="students-page__empty">
          <h2>{students.length === 0 ? 'Aucun élève' : 'Aucun élève trouvé'}</h2>
          <p>
            {students.length === 0
              ? 'Cet établissement ne possède encore aucun élève.'
              : 'Aucun élève ne correspond aux critères de recherche.'}
          </p>
          {students.length === 0 && canCreate ? (
            <button type="button" className="students-page__empty-action" onClick={openCreateForm}>Créer une fiche élève</button>
          ) : students.length > 0 ? (
            <button type="button" className="students-page__empty-action" onClick={() => setFilters(initialFilters)}>Effacer les filtres</button>
          ) : null}
        </div>
      )}
    </section>
  )
}

export default StudentsPage
