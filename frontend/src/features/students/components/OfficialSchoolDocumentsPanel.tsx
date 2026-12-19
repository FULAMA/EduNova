import { useCallback, useEffect, useState } from 'react'
import { ApiError } from '../../../shared/api/client'
import {
  downloadOfficialSchoolDocument,
  issueOfficialSchoolDocument,
  listOfficialSchoolDocuments,
  type OfficialSchoolDocument,
} from '../services/issued-school-documents.service'

import './OfficialSchoolDocumentsPanel.css'

const labels = {
  ENROLLMENT_CERTIFICATE: "Attestation d'inscription",
  SCHOOLING_CERTIFICATE: 'Certificat de scolarité',
}

export function OfficialSchoolDocumentsPanel({ studentId }: { studentId: string }) {
  const [items, setItems] = useState<OfficialSchoolDocument[]>([])
  const [documentType, setDocumentType] = useState<OfficialSchoolDocument['document_type']>('ENROLLMENT_CERTIFICATE')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      setItems(await listOfficialSchoolDocuments(studentId))
      setError(null)
    } catch (reason) {
      setError(reason instanceof ApiError && reason.status === 403
        ? "Votre rôle ne permet pas d'émettre des documents officiels."
        : 'Impossible de charger le registre des documents officiels.')
    } finally {
      setLoading(false)
    }
  }, [studentId])

  useEffect(() => { queueMicrotask(() => { void refresh() }) }, [refresh])

  async function issue() {
    if (busy) return
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      const created = await issueOfficialSchoolDocument(studentId, documentType)
      setNotice(`Document émis : ${created.document_number}. Le PDF est archivé dans le registre.`)
      await refresh()
    } catch (reason) {
      setError(reason instanceof ApiError && reason.status === 409
        ? reason.message || "Le dossier ne permet pas l'émission de ce document."
        : "L'émission du document a échoué. Vérifiez le profil de l'école et l'inscription active.")
    } finally {
      setBusy(false)
    }
  }

  async function download(item: OfficialSchoolDocument) {
    try {
      const blob = await downloadOfficialSchoolDocument(studentId, item.id)
      const url = URL.createObjectURL(blob)
      const anchor = window.document.createElement('a')
      anchor.href = url
      anchor.download = `${item.document_number}.pdf`
      anchor.click()
      URL.revokeObjectURL(url)
    } catch {
      setError('Le téléchargement du document a échoué.')
    }
  }

  return (
    <section className="official-documents" aria-labelledby="official-documents-title">
      <header className="official-documents__header">
        <div>
          <h2 id="official-documents-title">Documents officiels</h2>
          <p>Émission et registre des attestations de l’établissement.</p>
        </div>
        <span>{items.length} document(s) émis</span>
      </header>

      <div className="official-documents__issue">
        <label htmlFor="official-document-type">Type de document</label>
        <select id="official-document-type" value={documentType} onChange={(event) => setDocumentType(event.target.value as OfficialSchoolDocument['document_type'])}>
          {Object.entries(labels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
        <button type="button" disabled={busy} onClick={() => void issue()}>{busy ? 'Émission…' : 'Émettre le PDF'}</button>
      </div>

      <p className="official-documents__hint">L’émission exige un profil d’établissement configuré et une inscription active. Chaque numéro est attribué par le serveur et n’est jamais réutilisé.</p>
      {loading ? <p role="status">Chargement du registre…</p> : null}
      {!loading && items.length === 0 ? <p className="official-documents__empty">Aucun document officiel émis pour cet élève.</p> : null}
      {items.length > 0 ? (
        <ul className="official-documents__list">
          {items.map((item) => (
            <li key={item.id}>
              <div>
                <strong>{labels[item.document_type]}</strong>
                <span>{item.document_number}</span>
                <small>Émis le {new Date(item.issued_at).toLocaleString()}</small>
                <small>Empreinte SHA-256 : {item.pdf_sha256.slice(0, 16)}…</small>
              </div>
              <button type="button" onClick={() => void download(item)}>Télécharger</button>
            </li>
          ))}
        </ul>
      ) : null}
      {error ? <p className="official-documents__error" role="alert">{error}</p> : null}
      {notice ? <p className="official-documents__notice" role="status">{notice}</p> : null}
    </section>
  )
}
