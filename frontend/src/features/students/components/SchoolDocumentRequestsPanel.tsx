import { useCallback, useEffect, useState } from 'react'
import { ApiError } from '../../../shared/api/client'
import {
  decideSchoolDocumentRequest,
  issueSchoolDocumentRequest,
  listSchoolDocumentRequests,
  type SchoolDocumentRequest,
} from '../services/school-document-requests.service'

import './SchoolDocumentRequestsPanel.css'

const typeLabels = {
  ENROLLMENT_CERTIFICATE: "Attestation d'inscription",
  SCHOOLING_CERTIFICATE: 'Certificat de scolarité',
}
const statusLabels = {
  PENDING: 'En attente',
  APPROVED: 'Approuvée',
  REJECTED: 'Refusée',
  ISSUED: 'Document émis',
}

export function SchoolDocumentRequestsPanel({ studentId }: { studentId: string }) {
  const [items, setItems] = useState<SchoolDocumentRequest[]>([])
  const [reason, setReason] = useState('')
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      setItems(await listSchoolDocumentRequests(studentId))
      setError(null)
    } catch {
      setError('Impossible de charger les demandes administratives.')
    } finally {
      setLoading(false)
    }
  }, [studentId])

  useEffect(() => { queueMicrotask(() => { void refresh() }) }, [refresh])

  async function decide(item: SchoolDocumentRequest, decision: 'APPROVED' | 'REJECTED') {
    if (busyId) return
    if (decision === 'REJECTED' && !reason.trim()) {
      setError('Un motif est obligatoire pour refuser une demande.')
      return
    }
    setBusyId(item.id)
    setError(null)
    setNotice(null)
    try {
      await decideSchoolDocumentRequest(item.id, decision, reason.trim() || undefined)
      setReason('')
      setNotice(decision === 'APPROVED' ? 'Demande approuvée. Vous pouvez maintenant émettre le document.' : 'Demande refusée et motif enregistré.')
      await refresh()
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'La décision n’a pas pu être enregistrée.')
    } finally {
      setBusyId(null)
    }
  }

  async function issue(item: SchoolDocumentRequest) {
    if (busyId) return
    setBusyId(item.id)
    setError(null)
    setNotice(null)
    try {
      await issueSchoolDocumentRequest(item.id)
      setNotice('Document officiel émis et archivé dans le registre.')
      await refresh()
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'L’émission du document a échoué. Vérifiez la clé de chiffrement et le dossier scolaire.')
    } finally {
      setBusyId(null)
    }
  }

  return (
    <section className="school-document-requests" aria-labelledby="school-document-requests-title">
      <header className="school-document-requests__header">
        <div>
          <h2 id="school-document-requests-title">Demandes de documents</h2>
          <p>Traitement administratif, décisions motivées et émission contrôlée.</p>
        </div>
        <span>{items.filter((item) => item.status === 'PENDING').length} en attente</span>
      </header>

      {loading ? <p role="status">Chargement des demandes…</p> : null}
      {!loading && items.length === 0 ? <p className="school-document-requests__empty">Aucune demande pour cet élève.</p> : null}
      {items.length > 0 ? (
        <ul className="school-document-requests__list">
          {items.map((item) => (
            <li key={item.id}>
              <div className="school-document-requests__details">
                <div className="school-document-requests__title">
                  <strong>{typeLabels[item.document_type]}</strong>
                  <span data-status={item.status}>{statusLabels[item.status]}</span>
                </div>
                <small>Demandeur : {item.requester_role === 'PARENT' ? 'Parent' : 'Élève'}{item.requester_email ? ` · ${item.requester_email}` : ''}</small>
                <small>Reçue le {new Date(item.created_at).toLocaleString()}</small>
                {item.purpose ? <p>Motif de la demande : {item.purpose}</p> : null}
                {item.decision_reason ? <p>Décision : {item.decision_reason}</p> : null}
                {item.issued_document_id ? <small>Document archivé : {item.issued_document_id}</small> : null}
              </div>
              {item.status === 'PENDING' ? (
                <div className="school-document-requests__actions">
                  <textarea aria-label="Motif du refus" value={reason} onChange={(event) => setReason(event.target.value)} placeholder="Motif obligatoire en cas de refus" rows={2} />
                  <div>
                    <button type="button" disabled={busyId !== null} onClick={() => void decide(item, 'APPROVED')}>Approuver</button>
                    <button type="button" className="school-document-requests__reject" disabled={busyId !== null || !reason.trim()} onClick={() => void decide(item, 'REJECTED')}>Refuser</button>
                  </div>
                </div>
              ) : null}
              {item.status === 'APPROVED' ? (
                <button type="button" disabled={busyId !== null} onClick={() => void issue(item)}>{busyId === item.id ? 'Émission…' : 'Émettre le PDF'}</button>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
      {error ? <p className="school-document-requests__error" role="alert">{error}</p> : null}
      {notice ? <p className="school-document-requests__notice" role="status">{notice}</p> : null}
    </section>
  )
}
