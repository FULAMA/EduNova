import { useCallback, useEffect, useState, type FormEvent } from 'react'
import './PortalDocumentRequests.css'
import {
  createPortalDocumentRequest,
  downloadPortalDocumentRequest,
  listPortalDocumentRequests,
  type SchoolDocumentRequest,
} from '../services/school-document-requests.service'

type Audience = 'parent' | 'student'

const typeLabels = {
  ENROLLMENT_CERTIFICATE: "Attestation d'inscription",
  SCHOOLING_CERTIFICATE: 'Certificat de scolarité',
}
const statusLabels = {
  PENDING: 'En attente de traitement',
  APPROVED: 'Approuvée · émission à venir',
  REJECTED: 'Refusée',
  ISSUED: 'Document émis',
}

export function PortalDocumentRequests({ audience, studentId }: { audience: Audience; studentId: string }) {
  const [items, setItems] = useState<SchoolDocumentRequest[]>([])
  const [documentType, setDocumentType] = useState<SchoolDocumentRequest['document_type']>('ENROLLMENT_CERTIFICATE')
  const [purpose, setPurpose] = useState('')
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const refresh = useCallback(async () => {
    try {
      setItems(await listPortalDocumentRequests(audience))
      setError('')
    } catch {
      setError('Impossible de charger l’historique des demandes.')
    } finally {
      setLoading(false)
    }
  }, [audience])

  useEffect(() => { queueMicrotask(() => { void refresh() }) }, [refresh])

  async function download(requestId: string) {
    setError('')
    try {
      const blob = await downloadPortalDocumentRequest(audience, requestId)
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `edunova-${requestId}.pdf`
      anchor.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 0)
    } catch {
      setError('Le téléchargement du document est indisponible.')
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting) return
    setSubmitting(true)
    setError('')
    setNotice('')
    try {
      await createPortalDocumentRequest(audience, studentId, documentType, purpose.trim() || undefined)
      setPurpose('')
      setNotice('Votre demande a été transmise à l’administration.')
      await refresh()
    } catch {
      setError('La demande n’a pas pu être transmise. Vérifiez votre rattachement et réessayez.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="portal-content__section" aria-labelledby={`portal-document-requests-${audience}`}>
      <h2 id={`portal-document-requests-${audience}`}>Demandes de documents administratifs</h2>
      <form className="portal-document-request-form" onSubmit={(event) => void submit(event)}>
        <label>
          Document demandé
          <select value={documentType} onChange={(event) => setDocumentType(event.target.value as SchoolDocumentRequest['document_type'])}>
            {Object.entries(typeLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <label>
          Précision (facultatif)
          <textarea value={purpose} maxLength={500} rows={2} onChange={(event) => setPurpose(event.target.value)} placeholder="Ex. : dossier d’inscription dans un autre établissement" />
        </label>
        <button type="submit" disabled={submitting}>{submitting ? 'Envoi…' : 'Envoyer la demande'}</button>
      </form>
      {error ? <p role="alert">{error}</p> : null}
      {notice ? <p role="status">{notice}</p> : null}
      <h3>Historique de vos demandes</h3>
      {loading ? <p aria-busy="true">Chargement…</p> : null}
      {!loading && items.length === 0 ? <p>Aucune demande enregistrée.</p> : null}
      {items.length > 0 ? (
        <ul className="portal-content__list">
          {items.filter((item) => item.student_id === studentId).map((item) => (
            <li className="portal-content__item" key={item.id}>
              <div>
                <h3>{typeLabels[item.document_type]}</h3>
                <p>{statusLabels[item.status]}</p>
                <p>Soumise le {new Date(item.created_at).toLocaleDateString('fr-FR')}</p>
                {item.decision_reason ? <p>Motif : {item.decision_reason}</p> : null}
                {item.status === 'ISSUED' ? <button type="button" onClick={() => void download(item.id)}>Télécharger le PDF</button> : null}
              </div>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  )
}
