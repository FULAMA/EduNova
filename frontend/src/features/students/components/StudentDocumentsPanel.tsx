import { useCallback, useEffect, useState, type FormEvent } from 'react'

import { ApiError } from '../../../shared/api/client'
import {
  archiveStudentDocument, documentTypeLabels, downloadStudentDocument,
  listStudentDossierTimeline, listStudentDocuments, uploadStudentDocument,
  type StudentDocument, type StudentDossierTimelineEvent,
} from '../services/student-documents.service'

import './StudentDocumentsPanel.css'

const initialDraft = {
  document_type: 'BIRTH_CERTIFICATE', title: '', issued_on: '', expires_on: '', description: '',
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 403) return "Votre rôle ne permet pas d'accéder aux documents."
    if (error.status === 404) return "Élève ou document introuvable."
    if (error.status === 413) return 'Le fichier dépasse la limite de 5 Mo.'
    if (error.status === 415) return 'Format non autorisé ou fichier invalide. Formats : PDF, JPEG, PNG.'
    if (error.status === 422) return 'Vérifiez les champs, les dates et le fichier sélectionné.'
  }
  return 'Une erreur est survenue. Réessayez.'
}

function formatSize(bytes: number): string {
  return bytes < 1024 * 1024 ? `${Math.ceil(bytes / 1024)} Ko` : `${(bytes / (1024 * 1024)).toFixed(1)} Mo`
}

export function StudentDocumentsPanel({ studentId }: { studentId: string }) {
  const [documents, setDocuments] = useState<StudentDocument[]>([])
  const [timeline, setTimeline] = useState<StudentDossierTimelineEvent[]>([])
  const [draft, setDraft] = useState(initialDraft)
  const [file, setFile] = useState<File | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const [docs, events] = await Promise.all([
        listStudentDocuments(studentId), listStudentDossierTimeline(studentId),
      ])
      setDocuments(docs)
      setTimeline(events)
      setError(null)
    } catch (reason) {
      setError(errorMessage(reason))
    } finally {
      setLoading(false)
    }
  }, [studentId])

  useEffect(() => { queueMicrotask(() => { void refresh() }) }, [refresh])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (saving || !file) return
    setSaving(true)
    setError(null)
    setNotice(null)
    try {
      await uploadStudentDocument(studentId, file, draft)
      setDraft(initialDraft)
      setFile(null)
      const picker = event.currentTarget.querySelector<HTMLInputElement>('input[type="file"]')
      if (picker) picker.value = ''
      setNotice('Document ajouté au dossier et inscrit dans le journal administratif.')
      await refresh()
    } catch (reason) {
      setError(errorMessage(reason))
    } finally {
      setSaving(false)
    }
  }

  async function archive(document: StudentDocument) {
    if (saving || document.status !== 'ACTIVE') return
    setSaving(true)
    setError(null)
    try {
      await archiveStudentDocument(studentId, document.id)
      setNotice('Document archivé. Il reste consultable dans l’historique.')
      await refresh()
    } catch (reason) {
      setError(errorMessage(reason))
    } finally {
      setSaving(false)
    }
  }

  async function download(document: StudentDocument) {
    setError(null)
    try {
      const blob = await downloadStudentDocument(studentId, document.id)
      const url = URL.createObjectURL(blob)
      const anchor = window.document.createElement('a')
      anchor.href = url
      anchor.download = document.filename
      anchor.click()
      URL.revokeObjectURL(url)
    } catch (reason) {
      setError(errorMessage(reason))
    }
  }

  return (
    <section className="student-documents" aria-labelledby="student-documents-title">
      <header className="student-documents__header">
        <div>
          <h2 id="student-documents-title">Documents administratifs</h2>
          <p>Pièces du dossier, dates de validité et historique des opérations.</p>
        </div>
        <span>{documents.filter((item) => item.status === 'ACTIVE').length} actif(s)</span>
      </header>

      {loading ? <p role="status">Chargement des documents…</p> : null}
      {!loading && documents.length === 0 ? <p className="student-documents__empty">Aucun document enregistré.</p> : null}
      {documents.length > 0 ? (
        <div className="student-documents__list">
          {documents.map((item) => (
            <article className="student-documents__item" key={item.id}>
              <div className="student-documents__identity">
                <strong>{item.title}</strong>
                <span>{documentTypeLabels[item.document_type] ?? item.document_type}</span>
                <small>{item.filename} · {formatSize(item.file_size)} · {new Date(item.uploaded_at).toLocaleDateString()}</small>
                {item.expires_on ? <small>Expire le {new Date(item.expires_on).toLocaleDateString()}</small> : null}
                {item.status === 'ARCHIVED' ? <small>Archivé le {item.archived_at ? new Date(item.archived_at).toLocaleDateString() : '—'}</small> : null}
              </div>
              <div className="student-documents__actions">
                {item.status === 'ACTIVE' ? <button type="button" onClick={() => void download(item)}>Télécharger</button> : null}
                {item.status === 'ACTIVE' ? <button type="button" disabled={saving} onClick={() => void archive(item)}>Archiver</button> : null}
              </div>
            </article>
          ))}
        </div>
      ) : null}

      <form className="student-documents__form" onSubmit={(event) => void submit(event)}>
        <h3>Ajouter une pièce au dossier</h3>
        <div className="student-documents__fields">
          <label>Type de document<select value={draft.document_type} onChange={(event) => setDraft((value) => ({ ...value, document_type: event.target.value }))}>
            {Object.entries(documentTypeLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select></label>
          <label>Intitulé<input required minLength={2} maxLength={160} value={draft.title} onChange={(event) => setDraft((value) => ({ ...value, title: event.target.value }))} /></label>
          <label>Date d’émission<input type="date" value={draft.issued_on} onChange={(event) => setDraft((value) => ({ ...value, issued_on: event.target.value }))} /></label>
          <label>Date d’expiration<input type="date" value={draft.expires_on} min={draft.issued_on || undefined} onChange={(event) => setDraft((value) => ({ ...value, expires_on: event.target.value }))} /></label>
          <label className="student-documents__file">Fichier (PDF, JPEG, PNG — 5 Mo maximum)<input required type="file" accept="application/pdf,image/jpeg,image/png" onChange={(event) => setFile(event.target.files?.[0] ?? null)} /></label>
          <label>Description<textarea maxLength={1000} rows={2} value={draft.description} onChange={(event) => setDraft((value) => ({ ...value, description: event.target.value }))} /></label>
        </div>
        <p className="student-documents__hint">Les documents sont stockés dans la base de données de l’établissement et ne sont accessibles qu’à l’administration autorisée.</p>
        <button type="submit" disabled={saving || !file}>{saving ? 'Enregistrement…' : 'Enregistrer le document'}</button>
      </form>

      <details className="student-documents__timeline">
        <summary>Chronologie du dossier ({timeline.length} événements)</summary>
        {timeline.length === 0 ? <p>Aucun événement enregistré.</p> : (
          <ol>{timeline.map((event) => (
            <li key={event.id}>
              <div>
                <strong>{event.category === 'LIFECYCLE'
                  ? `Cycle de vie : ${event.action === 'STATUS_CHANGED' ? 'statut modifié' : event.action}`
                  : event.category === 'GUARDIAN'
                    ? `Responsables : ${event.action === 'LINK_CREATED' ? 'relation ajoutée' : event.action === 'CONTACT_UPDATED' ? 'coordonnées modifiées' : 'relation clôturée'}`
                    : event.category === 'OFFICIAL_DOCUMENT'
                      ? 'Document officiel émis'
                      : event.category === 'DOCUMENT_REQUEST'
                        ? event.action === 'SUBMITTED' ? 'Demande de document soumise' : event.action === 'APPROVED' ? 'Demande approuvée' : event.action === 'REJECTED' ? 'Demande refusée' : 'Document demandé émis'
                        : event.action === 'UPLOADED' ? 'Document ajouté' : event.action === 'DOWNLOADED' ? 'Document téléchargé' : 'Document archivé'}</strong>
                <small>Acteur : {event.actor_id.slice(0, 8)}{event.actor_role ? ` · ${event.actor_role}` : ''}</small>
              </div>
              <time>{new Date(event.occurred_at).toLocaleString()}</time>
            </li>
          ))}</ol>
        )}
      </details>

      {error ? <p className="student-documents__message" role="alert">{error}</p> : null}
      {notice ? <p className="student-documents__notice" role="status">{notice}</p> : null}
    </section>
  )
}
