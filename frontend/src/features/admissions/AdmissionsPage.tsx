import { useCallback, useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'

import { ApiError } from '../../shared/api/client'
import { useCurrentUser } from '../auth/components/useCurrentUser'
import { listAcademicClasses, type AcademicClass } from '../classes/classes.service'
import { listAcademicYears, type AcademicYear } from '../enrollments/enrollment.service'
import { listStudents } from '../students/services/student.service'
import type { Student } from '../students/types/student.types'
import {
  cancelAdmission,
  convertAdmission,
  createAdmissionApplication,
  decideAdmission,
  downloadAdmissionDocument,
  expireOverdueAdmissions,
  getAdmissionHistory,
  getAdmissionOptions,
  getAdmissionPolicy,
  listAdmissionApplications,
  listAdmissionDocumentRules,
  listAdmissionDocuments,
  prepareAdmissionDecision,
  requestAdmissionComplement,
  resolveAdmissionIdentity,
  resumeAdmissionReview,
  saveAdmissionPolicy,
  startAdmissionReview,
  submitAdmissionApplication,
  updateAdmissionApplication,
  updateAdmissionDocument,
  uploadAdmissionDocument,
  type AdmissionApplication,
  type AdmissionAuditEvent,
  type AdmissionDocument,
  type AdmissionDocumentRule,
  type AdmissionOptions,
  type AdmissionPolicy,
  type AdmissionStatus,
} from './admission.service'

import './AdmissionsPage.css'

const candidateFields = [
  { key: 'email', label: 'Adresse e-mail', type: 'email' },
  { key: 'phone', label: 'Téléphone', type: 'tel' },
  { key: 'post_name', label: 'Postnom', type: 'text' },
  { key: 'birth_date', label: 'Date de naissance', type: 'date' },
  { key: 'birth_place', label: 'Lieu de naissance', type: 'text' },
  { key: 'address', label: 'Adresse', type: 'text' },
  { key: 'father_name', label: 'Nom du père', type: 'text' },
  { key: 'father_profession', label: 'Profession du père', type: 'text' },
  { key: 'mother_name', label: 'Nom de la mère', type: 'text' },
  { key: 'mother_profession', label: 'Profession de la mère', type: 'text' },
  { key: 'guardian_name', label: 'Nom du tuteur', type: 'text' },
  { key: 'family_medical_history', label: 'Antécédents médicaux familiaux', type: 'text' },
  { key: 'previous_establishment', label: 'Établissement précédent', type: 'text' },
  { key: 'previous_class', label: 'Classe précédente', type: 'text' },
] as const

const statusLabels: Record<AdmissionApplication['status'], string> = {
  DRAFT: 'Brouillon', SUBMITTED: 'À examiner', UNDER_REVIEW: 'En examen',
  INCOMPLETE: 'Complément demandé', READY_FOR_DECISION: 'Prêt pour décision',
  ACCEPTED: 'Accepté', REFUSED: 'Refusé', CANCELLED: 'Annulé', EXPIRED: 'Expiré',
}

const emptyCandidate = Object.fromEntries(candidateFields.map(({ key }) => [key, ''])) as Record<string, string>
const pageSize = 50
const acceptedMimeTypes: AdmissionDocumentRule['mime_types'] = ['application/pdf', 'image/jpeg', 'image/png']

function errorMessage(error: unknown, fallback: string) {
  return error instanceof ApiError || error instanceof Error ? error.message : fallback
}

function Status({ value }: { value: AdmissionApplication['status'] }) {
  return <span className={`admissions__status admissions__status--${value.toLowerCase()}`}>{statusLabels[value]}</span>
}

export default function AdmissionsPage() {
  const user = useCurrentUser()
  const isManager = user.role === 'ADMIN' || user.role === 'DIRECTION'
  const [policy, setPolicy] = useState<AdmissionPolicy | null>(null)
  const [options, setOptions] = useState<AdmissionOptions>({ years: [], classes: [] })
  const [years, setYears] = useState<AcademicYear[]>([])
  const [classes, setClasses] = useState<AcademicClass[]>([])
  const [applications, setApplications] = useState<AdmissionApplication[]>([])
  const [selectedId, setSelectedId] = useState('')
  const selected = applications.find((item) => item.id === selectedId) ?? null
  const selectedStatus = selected?.status
  const [documents, setDocuments] = useState<AdmissionDocument[]>([])
  const [selectedDocumentRules, setSelectedDocumentRules] = useState<AdmissionDocumentRule[]>([])
  const [history, setHistory] = useState<AdmissionAuditEvent[]>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<AdmissionStatus | ''>('')
  const [offset, setOffset] = useState(0)
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [yearId, setYearId] = useState('')
  const [classId, setClassId] = useState('')
  const [optionId, setOptionId] = useState('')
  const [candidate, setCandidate] = useState<Record<string, string>>(emptyCandidate)
  const [requiredFields, setRequiredFields] = useState<string[]>([])
  const [allowedYears, setAllowedYears] = useState<string[]>([])
  const [allowedClasses, setAllowedClasses] = useState<string[]>([])
  const [documentRules, setDocumentRules] = useState<AdmissionDocumentRule[]>([])
  const [newCategory, setNewCategory] = useState('')
  const [reviewDays, setReviewDays] = useState('')
  const [complementDays, setComplementDays] = useState('')
  const [expirationDays, setExpirationDays] = useState('')
  const [reason, setReason] = useState('')
  const [documentReason, setDocumentReason] = useState('')
  const [uploadCategory, setUploadCategory] = useState('')
  const [identityReason, setIdentityReason] = useState('')
  const [matchedStudentId, setMatchedStudentId] = useState('')
  const [existingStudents, setExistingStudents] = useState<Student[]>([])

  const availableYears = isManager
    ? years.filter((item) => item.status === 'ACTIVE' && allowedYears.includes(item.id))
    : options.years
  const availableClasses = isManager
    ? classes.filter((item) => item.active && allowedClasses.includes(item.id)).map((item) => ({ ...item, options: options.classes.find((entry) => entry.id === item.id)?.options ?? [] }))
    : options.classes
  const classOptions = availableClasses.find((item) => item.id === classId)?.options ?? []
  const visibleApplications = useMemo(() => {
    const term = search.trim().toLocaleLowerCase()
    if (!term) return applications
    return applications.filter((item) => `${item.first_name} ${item.last_name} ${statusLabels[item.status]}`.toLocaleLowerCase().includes(term))
  }, [applications, search])
  const sameNameStudents = existingStudents.filter((student) =>
    student.firstName.trim().toLocaleLowerCase() === selected?.first_name.trim().toLocaleLowerCase()
    && student.lastName.trim().toLocaleLowerCase() === selected?.last_name.trim().toLocaleLowerCase())

  const selectApplication = useCallback((application?: AdmissionApplication) => {
    setSelectedId(application?.id ?? '')
    setDocuments([])
    setSelectedDocumentRules([])
    setHistory([])
    if (!application || application.status !== 'DRAFT') {
      setFirstName('')
      setLastName('')
      setYearId('')
      setClassId('')
      setOptionId('')
      setCandidate(emptyCandidate)
      setReason('')
      setDocumentReason('')
      setIdentityReason('')
      setMatchedStudentId('')
      return
    }
    setFirstName(application.first_name)
    setLastName(application.last_name)
    setYearId(application.target_year_id ?? '')
    setClassId(application.target_class_id ?? '')
    setOptionId(application.target_option_id ?? '')
    setCandidate({ ...emptyCandidate, ...Object.fromEntries(Object.entries(application.candidate_data).map(([key, value]) => [key, String(value)])) })
    setReason('')
    setDocumentReason('')
    setIdentityReason('')
    setMatchedStudentId('')
  }, [])

  async function refresh(showLoading = false, nextOffset = offset, nextStatus = statusFilter) {
    if (showLoading) setLoading(true)
    setError('')
    try {
      const items = await listAdmissionApplications(nextStatus || undefined, nextOffset, pageSize)
      setApplications(items)
      const currentSelection = selectedId ? items.find((item) => item.id === selectedId) : undefined
      if (selectedId && !currentSelection) selectApplication()
      else if (currentSelection && selectedStatus !== currentSelection.status) selectApplication(currentSelection)
    } catch (cause) {
      setError(errorMessage(cause, 'Impossible de charger les candidatures.'))
    } finally {
      if (showLoading) setLoading(false)
    }
  }

  useEffect(() => {
    let active = true
    async function load() {
      try {
        const [currentPolicy, admissionOptions, currentApplications] = await Promise.all([
          getAdmissionPolicy(), getAdmissionOptions(), listAdmissionApplications(),
        ])
        if (!active) return
        setPolicy(currentPolicy)
        setOptions(admissionOptions)
        setApplications(currentApplications)
        selectApplication(currentApplications[0])
        if (isManager) {
          const [allYears, allClasses] = await Promise.all([listAcademicYears(), listAcademicClasses()])
          if (!active) return
          setYears(allYears)
          setClasses(allClasses)
          setAllowedYears(currentPolicy?.allowed_year_ids ?? allYears.filter((item) => item.status === 'ACTIVE').map((item) => item.id))
          setAllowedClasses(currentPolicy?.allowed_class_ids ?? allClasses.filter((item) => item.active).map((item) => item.id))
        }
        setRequiredFields(currentPolicy?.required_fields ?? [])
        setDocumentRules(currentPolicy?.document_rules ?? [])
        setReviewDays(currentPolicy?.review_days ? String(currentPolicy.review_days) : '')
        setComplementDays(currentPolicy?.complement_days ? String(currentPolicy.complement_days) : '')
        setExpirationDays(currentPolicy?.expiration_days ? String(currentPolicy.expiration_days) : '')
      } catch (cause) {
        if (active) setError(errorMessage(cause, 'Impossible de charger le module des admissions.'))
      } finally {
        if (active) setLoading(false)
      }
    }
    void load()
    return () => { active = false }
  }, [isManager, selectApplication])

  useEffect(() => {
    let active = true
    if (!selectedId) return
    void Promise.all([listAdmissionDocuments(selectedId), listAdmissionDocumentRules(selectedId), getAdmissionHistory(selectedId)]).then(([items, rules, events]) => {
      if (active) {
        setDocuments(items)
        setSelectedDocumentRules(rules)
        setHistory(events)
        setUploadCategory((current) => rules.some((rule) => rule.category === current) ? current : (rules[0]?.category ?? ''))
      }
    }).catch((cause: unknown) => {
      if (active) setError(errorMessage(cause, 'Impossible de charger les pièces du dossier.'))
    })
    return () => { active = false }
  }, [selectedId])

  useEffect(() => {
    let active = true
    if (!isManager || selected?.status !== 'ACCEPTED') return
    void listStudents().then((items) => { if (active) setExistingStudents(items.filter((item) => item.status === 'active')) })
      .catch((cause: unknown) => { if (active) setError(errorMessage(cause, 'La recherche des élèves existants est indisponible.')) })
    return () => { active = false }
  }, [isManager, selected?.id, selected?.status])

  function payload() {
    const candidateData = Object.fromEntries(Object.entries(candidate).filter(([, value]) => value.trim()))
    return { first_name: firstName.trim(), last_name: lastName.trim(), candidate_data: candidateData,
      target_year_id: yearId, target_class_id: classId, target_option_id: optionId || null }
  }

  async function saveAndSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setBusy(true); setError(''); setNotice('')
    try {
      let application: AdmissionApplication
      if (selected?.status === 'DRAFT') {
        application = await updateAdmissionApplication(selected.id, selected.version, payload())
      } else {
        application = await createAdmissionApplication(payload())
      }
      selectApplication(application)
      const submitted = await submitAdmissionApplication(application.id, application.version)
      selectApplication(submitted)
      setNotice('Candidature transmise à la file d’examen. Aucune notification automatique n’est configurée.')
      await refresh()
    } catch (cause) {
      setError(errorMessage(cause, 'La candidature n’a pas pu être transmise.'))
      await refresh()
    } finally { setBusy(false) }
  }

  async function run(action: () => Promise<unknown>, success: string) {
    if (busy) return
    setBusy(true); setError(''); setNotice('')
    try {
      await action()
      setNotice(success)
      await refresh()
      if (selectedId) setDocuments(await listAdmissionDocuments(selectedId))
    } catch (cause) {
      setError(errorMessage(cause, 'Cette action n’a pas abouti.'))
      await refresh()
    } finally { setBusy(false) }
  }

  async function savePolicy(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setBusy(true); setError(''); setNotice('')
    try {
      const saved = await saveAdmissionPolicy({
        required_fields: requiredFields, document_rules: documentRules,
        allowed_year_ids: allowedYears, allowed_class_ids: allowedClasses,
        review_days: reviewDays ? Number(reviewDays) : null,
        complement_days: complementDays ? Number(complementDays) : null,
        expiration_days: expirationDays ? Number(expirationDays) : null,
      })
      setPolicy(saved)
      setOptions(await getAdmissionOptions())
      setNotice(`Règles d’admission enregistrées (version ${saved.version}).`)
    } catch (cause) {
      setError(errorMessage(cause, 'Les règles d’admission n’ont pas pu être enregistrées.'))
    } finally { setBusy(false) }
  }

  async function uploadFile(file: File, category: string, replacing?: string) {
    if (!selected) return
    setBusy(true); setError(''); setNotice('')
    try {
      await uploadAdmissionDocument(selected.id, file, category, replacing)
      setDocuments(await listAdmissionDocuments(selected.id))
      setNotice('Pièce déposée dans le dossier privé. Elle doit encore être vérifiée.')
    } catch (cause) {
      setError(errorMessage(cause, 'Cette pièce n’a pas pu être déposée.'))
    } finally { setBusy(false) }
  }

  async function processExpiredApplications() {
    if (!window.confirm('Traiter les dossiers dont le délai configuré est dépassé ?')) return
    setBusy(true); setError(''); setNotice('')
    try {
      const result = await expireOverdueAdmissions()
      setNotice(`${result.expired_count} candidature${result.expired_count === 1 ? '' : 's'} expirée${result.expired_count === 1 ? '' : 's'}.`)
      await refresh(true, offset, statusFilter)
    } catch (cause) {
      setError(errorMessage(cause, 'Le traitement des échéances a échoué.'))
    } finally { setBusy(false) }
  }

  const allowedDocuments = selectedDocumentRules
  const categoryForUpload = uploadCategory || allowedDocuments[0]?.category || ''

  return (
    <main className="admissions">
      <header className="admissions__header">
        <div><p className="admissions__eyebrow">Scolarité · Admission</p><h1>Candidatures</h1>
          <p>Recevez les dossiers, vérifiez les pièces et préparez l’inscription du candidat accepté.</p></div>
        <button type="button" className="admissions__button admissions__button--light" disabled={loading || busy} onClick={() => void refresh(true)}>Actualiser</button>
      </header>

      {error ? <p className="admissions__message admissions__message--error" role="alert">{error}</p> : null}
      {notice ? <p className="admissions__message admissions__message--success" role="status">{notice}</p> : null}

      {isManager ? <details className="admissions__setup" open={!policy}>
        <summary><span><strong>Règles d’admission</strong><small>Choisissez les années, classes, champs et pièces demandés.</small></span><span>{policy ? `Version ${policy.version}` : 'À configurer'}</span></summary>
        <form onSubmit={(event) => void savePolicy(event)} className="admissions__setup-body">
          <fieldset><legend>Années scolaires autorisées</legend>
            {years.filter((item) => item.status === 'ACTIVE').length ? years.filter((item) => item.status === 'ACTIVE').map((item) => <label key={item.id} className="admissions__check"><input type="checkbox" checked={allowedYears.includes(item.id)} onChange={() => setAllowedYears((current) => current.includes(item.id) ? current.filter((id) => id !== item.id) : [...current, item.id])} />{item.label}</label>) : <p>Aucune année active. Activez une année dans Configuration scolaire avant de poursuivre.</p>}
          </fieldset>
          <fieldset><legend>Classes ouvertes aux candidatures</legend>
            {classes.filter((item) => item.active).map((item) => <label key={item.id} className="admissions__check"><input type="checkbox" checked={allowedClasses.includes(item.id)} onChange={() => setAllowedClasses((current) => current.includes(item.id) ? current.filter((id) => id !== item.id) : [...current, item.id])} />{item.name}</label>)}
          </fieldset>
          <fieldset><legend>Informations à demander</legend><div className="admissions__checks">
            {candidateFields.map(({ key, label }) => <label key={key} className="admissions__check"><input type="checkbox" checked={requiredFields.includes(key)} onChange={() => setRequiredFields((current) => current.includes(key) ? current.filter((item) => item !== key) : [...current, key])} />{label}</label>)}
          </div></fieldset>
          <fieldset><legend>Pièces à fournir</legend>
            {documentRules.map((rule, index) => <div className="admissions__rule" key={`${rule.category}-${index}`}><strong>{rule.category}</strong><label className="admissions__check"><input type="checkbox" checked={rule.required} onChange={(event) => setDocumentRules((current) => current.map((item, i) => i === index ? { ...item, required: event.target.checked } : item))} />Obligatoire</label><label className="admissions__rule-size">Taille maximale (Mo)<input type="number" min="1" max="5" value={Math.max(1, Math.round(rule.max_bytes / (1024 * 1024)))} onChange={(event) => setDocumentRules((current) => current.map((item, i) => i === index ? { ...item, max_bytes: Number(event.target.value || 1) * 1024 * 1024 } : item))} /></label><button type="button" className="admissions__text-button" onClick={() => setDocumentRules((current) => current.filter((_, i) => i !== index))}>Retirer</button><small>PDF, JPG ou PNG</small></div>)}
            <div className="admissions__inline"><label>Nouvelle pièce<input value={newCategory} maxLength={60} onChange={(event) => setNewCategory(event.target.value)} placeholder="Ex. Bulletin scolaire" /></label><button type="button" className="admissions__button admissions__button--light" disabled={!newCategory.trim() || documentRules.some((item) => item.category.toLocaleLowerCase() === newCategory.trim().toLocaleLowerCase())} onClick={() => { setDocumentRules((current) => [...current, { category: newCategory.trim(), required: false, mime_types: acceptedMimeTypes, max_bytes: 5 * 1024 * 1024 }]); setNewCategory('') }}>Ajouter cette pièce</button></div>
          </fieldset>
          <fieldset className="admissions__deadlines"><legend>Délais en jours (facultatif)</legend>
            <label>Délai d’examen<input type="number" min="1" max="3650" value={reviewDays} onChange={(event) => setReviewDays(event.target.value)} placeholder="Sans échéance" /></label>
            <label>Délai pour un complément<input type="number" min="1" max="3650" value={complementDays} onChange={(event) => setComplementDays(event.target.value)} placeholder="Non configuré" /></label>
            <label>Expiration du dossier<input type="number" min="1" max="3650" value={expirationDays} onChange={(event) => setExpirationDays(event.target.value)} placeholder="Désactivée" /></label>
          </fieldset>
          <p className="admissions__hint">L’expiration est déclenchée manuellement par un administrateur ou la direction. Aucun courriel ou SMS n’est envoyé par ce module.</p>
          <div className="admissions__inline"><button type="submit" className="admissions__button" disabled={busy || allowedYears.length === 0 || allowedClasses.length === 0}>Enregistrer les règles</button>{policy?.expiration_days ? <button type="button" className="admissions__button admissions__button--light" disabled={busy} onClick={() => void processExpiredApplications()}>Traiter les échéances échues</button> : null}</div>
        </form>
      </details> : null}

      {!policy ? <section className="admissions__empty"><h2>Le module n’est pas encore configuré</h2><p>Un administrateur ou la direction doit choisir les années, classes et pièces à demander.</p></section> : <div className="admissions__layout">
        <section className="admissions__panel admissions__panel--list" aria-label="Liste des candidatures">
          <div className="admissions__panel-title"><div><h2>Dossiers reçus</h2><p>{applications.length} candidature{applications.length === 1 ? '' : 's'}</p></div><button type="button" className="admissions__text-button" onClick={() => selectApplication()}>Nouvelle</button></div>
          <label className="admissions__search">Rechercher un candidat<input type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Nom ou statut" /></label>
          <label className="admissions__search">Filtrer par statut<select value={statusFilter} onChange={(event) => { const nextStatus = event.target.value as AdmissionStatus | ''; setStatusFilter(nextStatus); setOffset(0); void refresh(false, 0, nextStatus) }}><option value="">Tous les statuts</option>{Object.entries(statusLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
          {loading ? <p className="admissions__empty">Chargement des dossiers…</p> : visibleApplications.length ? <ul className="admissions__list">
            {visibleApplications.map((item) => <li key={item.id}><button type="button" className={`admissions__list-item ${selectedId === item.id ? 'is-selected' : ''}`} onClick={() => selectApplication(item)}><span><strong>{item.first_name} {item.last_name}</strong><small>Reçu le {new Date(item.created_at).toLocaleDateString()}</small></span><Status value={item.status} /></button></li>)}
          </ul> : <p className="admissions__empty">Aucun dossier trouvé. Créez une candidature avec le formulaire ci-dessous.</p>}
          <div className="admissions__pagination"><button type="button" className="admissions__button admissions__button--light" disabled={busy || offset === 0} onClick={() => { const next = Math.max(0, offset - pageSize); setOffset(next); void refresh(false, next, statusFilter) }}>Précédent</button><span>Dossiers {applications.length ? offset + 1 : 0}–{offset + applications.length}</span><button type="button" className="admissions__button admissions__button--light" disabled={busy || applications.length < pageSize} onClick={() => { const next = offset + pageSize; setOffset(next); void refresh(false, next, statusFilter) }}>Suivant</button></div>

          <form className="admissions__candidate-form" onSubmit={(event) => void saveAndSubmit(event)}>
            <h2>{selected?.status === 'DRAFT' ? 'Compléter le brouillon' : 'Nouvelle candidature'}</h2>
            <p>Les champs marqués par * sont requis par l’établissement.</p>
            <div className="admissions__form-grid">
              <label>Prénom *<input required maxLength={100} value={firstName} onChange={(event) => setFirstName(event.target.value)} /></label>
              <label>Nom *<input required maxLength={100} value={lastName} onChange={(event) => setLastName(event.target.value)} /></label>
              <label>Année scolaire *<select required value={yearId} onChange={(event) => setYearId(event.target.value)}><option value="">Choisir l’année</option>{availableYears.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
              <label>Classe *<select required value={classId} onChange={(event) => { setClassId(event.target.value); setOptionId('') }}><option value="">Choisir la classe</option>{availableClasses.filter((item) => isManager ? allowedClasses.includes(item.id) : true).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
              {classOptions.length ? <label>Option *<select required value={optionId} onChange={(event) => setOptionId(event.target.value)}><option value="">Choisir l’option</option>{classOptions.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label> : null}
              {candidateFields.map(({ key, label, type }) => <label key={key}>{label}{requiredFields.includes(key) ? ' *' : ''}<input type={type} maxLength={key === 'family_medical_history' ? 1000 : key === 'address' ? 300 : 180} required={requiredFields.includes(key)} value={candidate[key] ?? ''} onChange={(event) => setCandidate((current) => ({ ...current, [key]: event.target.value }))} /></label>)}
            </div>
            <button type="submit" className="admissions__button" disabled={busy || !policy || availableYears.length === 0 || availableClasses.length === 0}>{busy ? 'Enregistrement…' : 'Enregistrer et transmettre'}</button>
          </form>
        </section>

        <section className="admissions__panel admissions__panel--detail" aria-label="Détail de la candidature">
          {!selected ? <div className="admissions__empty"><h2>Choisissez un dossier</h2><p>Les pièces et prochaines actions apparaîtront ici.</p></div> : <>
            <div className="admissions__detail-header"><div><p className="admissions__eyebrow">Dossier de candidature</p><h2>{selected.first_name} {selected.last_name}</h2><Status value={selected.status} /></div><small>Version {selected.version}</small></div>
            <div className="admissions__actions">
              {selected.status === 'DRAFT' ? <button type="button" className="admissions__button" disabled={busy} onClick={() => void run(() => submitAdmissionApplication(selected.id, selected.version), 'Candidature transmise à la file d’examen.')}>Transmettre le brouillon</button> : null}
              {selected.status === 'SUBMITTED' ? <button type="button" className="admissions__button" disabled={busy} onClick={() => void run(() => startAdmissionReview(selected.id, selected.version), 'Examen commencé.')}>Commencer l’examen</button> : null}
              {selected.status === 'UNDER_REVIEW' ? <>
                {policy.complement_days ? <div className="admissions__action-box"><label>Information manquante<textarea value={reason} onChange={(event) => setReason(event.target.value)} maxLength={500} placeholder="Expliquez ce que la famille doit compléter." /></label><button type="button" className="admissions__button admissions__button--light" disabled={busy || !reason.trim()} onClick={() => void run(() => requestAdmissionComplement(selected.id, selected.version, reason), 'Complément demandé. Contactez la famille : aucune notification automatique n’est configurée.')}>Demander un complément</button></div> : null}
                <button type="button" className="admissions__button" disabled={busy} onClick={() => void run(() => prepareAdmissionDecision(selected.id, selected.version), 'Dossier préparé pour décision.')}>Vérifier le dossier complet</button>
              </> : null}
              {selected.status === 'INCOMPLETE' ? <button type="button" className="admissions__button" disabled={busy} onClick={() => void run(() => resumeAdmissionReview(selected.id, selected.version), 'L’examen a repris.')}>Reprendre l’examen</button> : null}
              {selected.status === 'READY_FOR_DECISION' && isManager ? <div className="admissions__action-box"><label>Motif de décision *<textarea value={reason} onChange={(event) => setReason(event.target.value)} maxLength={500} /></label><div className="admissions__inline"><button type="button" className="admissions__button" disabled={busy || !reason.trim()} onClick={() => { if (window.confirm('Accepter cette candidature ?')) void run(() => decideAdmission(selected.id, selected.version, true, reason), 'Candidature acceptée.') }}>Accepter</button><button type="button" className="admissions__button admissions__button--danger" disabled={busy || !reason.trim()} onClick={() => { if (window.confirm('Refuser cette candidature ?')) void run(() => decideAdmission(selected.id, selected.version, false, reason), 'Candidature refusée.') }}>Refuser</button></div></div> : null}
              {selected.status === 'ACCEPTED' && isManager && !selected.converted_at ? <div className="admissions__action-box"><h3>Rattacher le candidat à un dossier élève</h3><p>Vérifiez les homonymes avant de créer un nouvel élève.</p>
                {sameNameStudents.length ? <><label>Élève existant correspondant<select value={matchedStudentId} onChange={(event) => setMatchedStudentId(event.target.value)}><option value="">Choisir un dossier existant</option>{sameNameStudents.map((student) => <option key={student.id} value={student.id}>{student.firstName} {student.lastName}{student.studentNumber ? ` · ${student.studentNumber}` : ''}</option>)}</select></label><label>Motif de rapprochement *<textarea value={identityReason} onChange={(event) => setIdentityReason(event.target.value)} maxLength={500} /></label><button type="button" className="admissions__button admissions__button--light" disabled={busy || !matchedStudentId || !identityReason.trim()} onClick={() => void run(() => resolveAdmissionIdentity(selected.id, { version: selected.version, student_id: matchedStudentId, reason: identityReason }), 'Candidat rattaché au dossier élève choisi.')}>Rattacher au dossier existant</button></> : <p>Aucun élève actif portant exactement ce nom n’a été trouvé.</p>}
                <label>Motif de création d’un nouveau dossier élève *<textarea value={identityReason} onChange={(event) => setIdentityReason(event.target.value)} maxLength={500} placeholder="Confirmez le contrôle des homonymes." /></label>
                <button type="button" className="admissions__button" disabled={busy || !identityReason.trim()} onClick={() => void run(() => resolveAdmissionIdentity(selected.id, { version: selected.version, confirm_new_student: true, reason: identityReason }), 'Création d’un nouveau dossier confirmée.')}>Confirmer qu’il s’agit d’un nouvel élève</button>
              </div> : null}
              {selected.status === 'ACCEPTED' && isManager && !selected.converted_at && (selected.matched_student_id || selected.create_new_confirmed_by) ? <button type="button" className="admissions__button" disabled={busy} onClick={() => { if (window.confirm('Créer ou rattacher l’élève, son inscription et son affectation en une seule opération ?')) void run(() => convertAdmission(selected.id, selected.version), 'Conversion terminée : élève, inscription et affectation liés.') }}>Créer l’élève et son inscription</button> : null}
              {selected.converted_at ? <p className="admissions__message admissions__message--success">Dossier élève créé : l’inscription et l’affectation sont liées à cette candidature.</p> : null}
              {['DRAFT', 'SUBMITTED', 'UNDER_REVIEW'].includes(selected.status) ? <div className="admissions__action-box"><label>Motif d’annulation *<textarea value={reason} onChange={(event) => setReason(event.target.value)} maxLength={500} /></label><button type="button" className="admissions__button admissions__button--danger" disabled={busy || !reason.trim()} onClick={() => { if (window.confirm('Annuler cette candidature ?')) void run(() => cancelAdmission(selected.id, selected.version, reason), 'Candidature annulée et motif enregistré.') }}>Annuler la candidature</button></div> : null}
            </div>

            <section className="admissions__documents"><div><h3>Pièces du dossier</h3><p>Les fichiers restent privés et sont chiffrés au stockage.</p></div>
              {allowedDocuments.length ? <label className="admissions__upload">Ajouter une pièce
                <select aria-label="Catégorie de pièce" value={categoryForUpload} onChange={(event) => setUploadCategory(event.target.value)}><option value="">Choisir une catégorie</option>{allowedDocuments.map((rule) => <option key={rule.category} value={rule.category}>{rule.category}{rule.required ? ' · obligatoire' : ''}</option>)}</select>
                <input id="admission-file" type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" disabled={busy || !categoryForUpload || ['REFUSED', 'CANCELLED', 'EXPIRED'].includes(selected.status) || Boolean(selected.converted_at)} onChange={(event) => { const file = event.target.files?.[0]; if (file && categoryForUpload) void uploadFile(file, categoryForUpload); event.currentTarget.value = '' }} />
                <small>PDF, JPG ou PNG · maximum 5 Mo</small>
              </label> : <p className="admissions__hint">Aucune catégorie de pièce n’est configurée.</p>}
              {documents.some((item) => item.status === 'PENDING' || item.status === 'VERIFIED') ? <label>Motif de remplacement (facultatif sauf demande de remplacement)<textarea value={documentReason} onChange={(event) => setDocumentReason(event.target.value)} maxLength={500} /></label> : null}
              {documents.length ? <ul className="admissions__documents-list">{documents.map((item) => <li key={item.id}><div><strong>{item.category}</strong><span>{item.filename} · {(item.file_size / 1024 / 1024).toFixed(2)} Mo</span><StatusDocument status={item.status} />{item.verification_reason ? <small>{item.verification_reason}</small> : null}</div><div className="admissions__inline"><button type="button" className="admissions__text-button" disabled={busy} onClick={() => void downloadAdmissionDocument(selected.id, item).catch((cause: unknown) => setError(errorMessage(cause, 'Téléchargement impossible.')))}>Télécharger</button>{item.status === 'PENDING' ? <><button type="button" className="admissions__text-button" disabled={busy} onClick={() => void run(() => updateAdmissionDocument(selected.id, item.id, 'VERIFIED'), 'Pièce vérifiée.')}>Vérifier</button><button type="button" className="admissions__text-button" disabled={busy || !documentReason.trim()} onClick={() => void run(() => updateAdmissionDocument(selected.id, item.id, 'REPLACEMENT_REQUESTED', documentReason), 'Remplacement de la pièce demandé.')}>Demander un remplacement</button></> : null}{item.status === 'VERIFIED' ? <button type="button" className="admissions__text-button" disabled={busy || !documentReason.trim()} onClick={() => void run(() => updateAdmissionDocument(selected.id, item.id, 'REPLACEMENT_REQUESTED', documentReason), 'Remplacement de la pièce demandé.')}>Demander un remplacement</button> : null}{item.status === 'REPLACEMENT_REQUESTED' || item.status === 'REJECTED' ? <label className="admissions__text-button">Remplacer<input type="file" hidden accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" onChange={(event) => { const file = event.target.files?.[0]; if (file) void uploadFile(file, item.category, item.id); event.currentTarget.value = '' }} /></label> : null}</div></li>)}</ul> : <p className="admissions__empty">Aucune pièce déposée.</p>}
            </section>
            <section className="admissions__history"><h3>Historique du dossier</h3>{history.length ? <ol>{history.map((event) => <li key={event.id}><span>{event.action.replaceAll('_', ' ')}</span><small>{new Date(event.occurred_at).toLocaleString()} · version {event.application_version}</small>{event.reason ? <p>{event.reason}</p> : null}</li>)}</ol> : <p>Aucun événement enregistré.</p>}</section>
          </>}
        </section>
      </div>}
    </main>
  )
}

function StatusDocument({ status }: { status: AdmissionDocument['status'] }) {
  const labels: Record<AdmissionDocument['status'], string> = { PENDING: 'À vérifier', VERIFIED: 'Vérifiée', REJECTED: 'Refusée', REPLACEMENT_REQUESTED: 'Remplacement demandé', SUPERSEDED: 'Remplacée', ARCHIVED: 'Archivée' }
  return <span className={`admissions__document-status admissions__document-status--${status.toLowerCase()}`}>{labels[status]}</span>
}
