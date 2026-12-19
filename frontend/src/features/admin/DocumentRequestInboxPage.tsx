import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import { ApiError } from '../../shared/api/client'
import { formatDateTime } from '../../shared/utils/format'
import { useCurrentUser } from '../auth/components/useCurrentUser'
import {
  decideSchoolDocumentRequest,
  issueSchoolDocumentRequest,
  listAdminDocumentRequestQueue,
  type DocumentRequestQueueFilters,
  type SchoolDocumentRequest,
} from '../students/services/school-document-requests.service'

import './DocumentRequestInboxPage.css'

const PAGE_SIZE = 25

const statusLabels: Record<SchoolDocumentRequest['status'], string> = {
  PENDING: 'En attente',
  APPROVED: 'Approuvée',
  REJECTED: 'Refusée',
  ISSUED: 'Émise',
}
const typeLabels: Record<SchoolDocumentRequest['document_type'], string> = {
  ENROLLMENT_CERTIFICATE: "Attestation d'inscription",
  SCHOOLING_CERTIFICATE: 'Certificat de scolarité',
}

export default function DocumentRequestInboxPage() {
  const user = useCurrentUser()
  const [items, setItems] = useState<SchoolDocumentRequest[]>([])
  const [status, setStatus] = useState<DocumentRequestQueueFilters['status']>('')
  const [documentType, setDocumentType] = useState<DocumentRequestQueueFilters['documentType']>('')
  const [search, setSearch] = useState('')
  const [createdFrom, setCreatedFrom] = useState('')
  const [createdTo, setCreatedTo] = useState('')
  const [applied, setApplied] = useState<DocumentRequestQueueFilters>({})
  const [offset, setOffset] = useState(0)
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [rejectId, setRejectId] = useState<string | null>(null)
  const [reason, setReason] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const refresh = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const result = await listAdminDocumentRequestQueue({ ...applied, limit: PAGE_SIZE, offset })
      setItems(result)
    } catch (cause) {
      setItems([])
      setError(cause instanceof ApiError ? cause.message : 'La boîte de réception administrative est indisponible.')
    } finally {
      setLoading(false)
    }
  }, [applied, offset])

  useEffect(() => {
    let active = true
    queueMicrotask(() => { if (active) void refresh() })
    return () => { active = false }
  }, [refresh])

  function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setOffset(0)
    setApplied({ status, documentType, search, createdFrom, createdTo })
    setNotice('')
  }

  function resetFilters() {
    setStatus('')
    setDocumentType('')
    setSearch('')
    setCreatedFrom('')
    setCreatedTo('')
    setOffset(0)
    setApplied({})
    setNotice('')
  }

  async function decide(item: SchoolDocumentRequest, decision: 'APPROVED' | 'REJECTED') {
    if (busyId) return
    if (decision === 'REJECTED' && !reason.trim()) {
      setError('Le motif de refus est obligatoire.')
      return
    }
    setBusyId(item.id)
    setError('')
    setNotice('')
    try {
      await decideSchoolDocumentRequest(item.id, decision, decision === 'REJECTED' ? reason.trim() : undefined)
      setReason('')
      setRejectId(null)
      setNotice(decision === 'APPROVED' ? 'Demande approuvée. Le document peut maintenant être émis.' : 'Demande refusée. Le motif a été enregistré.')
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
    setError('')
    setNotice('')
    try {
      await issueSchoolDocumentRequest(item.id)
      setNotice('Document officiel émis et archivé. Le demandeur peut le télécharger depuis son portail.')
      await refresh()
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Émission impossible. Vérifiez la configuration de chiffrement des documents.')
    } finally {
      setBusyId(null)
    }
  }

  const pendingOnPage = items.filter((item) => item.status === 'PENDING').length
  const approvedOnPage = items.filter((item) => item.status === 'APPROVED').length

  return (
    <section className="document-inbox" aria-labelledby="document-inbox-title">
      <header className="document-inbox__header">
        <div>
          <p className="document-inbox__eyebrow">Administration · Secrétariat</p>
          <h1 id="document-inbox-title">Demandes administratives</h1>
          <p>Centralisez les demandes de documents, contrôlez les décisions et suivez les émissions officielles.</p>
        </div>
        <button type="button" className="document-inbox__refresh" onClick={() => void refresh()} disabled={loading}>
          Actualiser
        </button>
      </header>

      <div className="document-inbox__metrics" aria-label="Indicateurs de la page affichée">
        <article><span>Demandes affichées</span><strong>{items.length}</strong></article>
        <article><span>En attente</span><strong>{pendingOnPage}</strong></article>
        <article><span>À émettre</span><strong>{approvedOnPage}</strong></article>
      </div>

      <form className="document-inbox__filters" onSubmit={applyFilters}>
        <label>Rechercher
          <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Nom de l'élève, e-mail, motif" />
        </label>
        <label>Statut
          <select value={status} onChange={(event) => setStatus(event.target.value as typeof status)}>
            <option value="">Tous les statuts</option>
            <option value="PENDING">En attente</option>
            <option value="APPROVED">Approuvées</option>
            <option value="REJECTED">Refusées</option>
            <option value="ISSUED">Émises</option>
          </select>
        </label>
        <label>Document
          <select value={documentType} onChange={(event) => setDocumentType(event.target.value as typeof documentType)}>
            <option value="">Tous les documents</option>
            <option value="ENROLLMENT_CERTIFICATE">Attestation d'inscription</option>
            <option value="SCHOOLING_CERTIFICATE">Certificat de scolarité</option>
          </select>
        </label>
        <label>Du
          <input type="date" value={createdFrom} onChange={(event) => setCreatedFrom(event.target.value)} />
        </label>
        <label>Au
          <input type="date" value={createdTo} min={createdFrom || undefined} onChange={(event) => setCreatedTo(event.target.value)} />
        </label>
        <div className="document-inbox__filter-actions">
          <button type="submit">Appliquer</button>
          <button type="button" className="document-inbox__secondary" onClick={resetFilters}>Réinitialiser</button>
        </div>
      </form>

      {error ? <p className="document-inbox__error" role="alert">{error}</p> : null}
      {notice ? <p className="document-inbox__notice" role="status">{notice}</p> : null}
      {loading ? <p className="document-inbox__loading" role="status" aria-busy="true">Chargement de la boîte de réception…</p> : null}

      {!loading && items.length === 0 ? (
        <div className="document-inbox__empty">
          <h2>Aucune demande trouvée</h2>
          <p>Modifiez les filtres ou revenez plus tard : les nouvelles demandes apparaîtront ici.</p>
        </div>
      ) : null}

      {!loading && items.length > 0 ? (
        <>
          <div className="document-inbox__table-wrap">
            <table className="document-inbox__table">
              <thead><tr><th>Élève</th><th>Document</th><th>Demandeur</th><th>Réception</th><th>Statut</th><th>Traitement</th></tr></thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id}>
                    <td><strong>{item.student_first_name} {item.student_last_name}</strong><small>{item.student_id}</small></td>
                    <td>{typeLabels[item.document_type]}{item.purpose ? <small>Motif : {item.purpose}</small> : null}</td>
                    <td>{item.requester_role === 'PARENT' ? 'Parent' : 'Élève'}<small>{item.requester_email || 'E-mail non renseigné'}</small></td>
                    <td>{formatDateTime(item.created_at)}</td>
                    <td><span className={`document-inbox__status document-inbox__status--${item.status.toLowerCase()}`}>{statusLabels[item.status]}</span>{item.decision_reason ? <small>{item.decision_reason}</small> : null}</td>
                    <td className="document-inbox__actions">
                      {item.status === 'PENDING' ? (
                        <>
                          <button type="button" disabled={busyId !== null} onClick={() => void decide(item, 'APPROVED')}>Approuver</button>
                          {rejectId === item.id ? (
                            <div className="document-inbox__reject">
                              <label>Motif du refus<textarea value={reason} onChange={(event) => setReason(event.target.value)} rows={2} maxLength={1000} /></label>
                              <button type="button" disabled={busyId !== null || !reason.trim()} onClick={() => void decide(item, 'REJECTED')}>Confirmer le refus</button>
                              <button type="button" className="document-inbox__secondary" onClick={() => { setRejectId(null); setReason('') }}>Annuler</button>
                            </div>
                          ) : <button type="button" className="document-inbox__danger" disabled={busyId !== null} onClick={() => { setRejectId(item.id); setReason('') }}>Refuser</button>}
                        </>
                      ) : null}
                      {item.status === 'APPROVED' ? <button type="button" disabled={busyId !== null} onClick={() => void issue(item)}>{busyId === item.id ? 'Émission…' : 'Émettre le PDF'}</button> : null}
                      {item.status === 'REJECTED' ? <span className="document-inbox__muted">Clôturée</span> : null}
                      {item.status === 'ISSUED' ? <span className="document-inbox__muted">PDF archivé</span> : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <nav className="document-inbox__pagination" aria-label="Pagination des demandes">
            <button type="button" className="document-inbox__secondary" disabled={offset === 0 || loading} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}>Précédent</button>
            <span>Page {Math.floor(offset / PAGE_SIZE) + 1}</span>
            <button type="button" disabled={items.length < PAGE_SIZE || loading} onClick={() => setOffset(offset + PAGE_SIZE)}>Suivant</button>
          </nav>
        </>
      ) : null}
      <p className="document-inbox__footnote">Connecté comme {user.role}. Les actions sont contrôlées côté serveur et journalisées.</p>
    </section>
  )
}
