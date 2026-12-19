import { useCallback, useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'

import { ApiError } from '../../shared/api/client'
import { listStaffDirectory, type StaffMember } from './staff.service'
import {
  assignSecretariatRequest, listSecretariatNotifications, listSecretariatWorkItems,
  markSecretariatNotificationRead, updateSecretariatWorkStatus,
  type SecretariatNotification, type SecretariatWorkItem,
} from './secretariat.service'
import './SecretariatWorkflowPage.css'

const documentLabels: Record<string, string> = {
  ENROLLMENT_CERTIFICATE: "Attestation d'inscription",
  SCHOOLING_CERTIFICATE: 'Certificat de scolarité',
}
const requestStatusLabels: Record<string, string> = {
  PENDING: 'En attente de décision',
  APPROVED: 'Approuvée',
  REJECTED: 'Refusée',
  ISSUED: 'Document délivré',
}
const workStatusLabels: Record<string, string> = {
  OPEN: 'À traiter',
  IN_PROGRESS: 'En cours',
  COMPLETED: 'Clôturé',
}

type QueueFilter = 'ALL' | 'UNASSIGNED' | 'OPEN' | 'IN_PROGRESS' | 'COMPLETED'

export default function SecretariatWorkflowPage() {
  const [items, setItems] = useState<SecretariatWorkItem[]>([])
  const [staff, setStaff] = useState<StaffMember[]>([])
  const [notifications, setNotifications] = useState<SecretariatNotification[]>([])
  const [requestId, setRequestId] = useState('')
  const [assigneeId, setAssigneeId] = useState('')
  const [dueAt, setDueAt] = useState('')
  const [notes, setNotes] = useState('')
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState<QueueFilter>('ALL')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)

  const refresh = useCallback(async () => {
    setError('')
    try {
      const [workItems, members, inbox] = await Promise.all([
        listSecretariatWorkItems(),
        listStaffDirectory({ limit: 100, status: 'ACTIVE' }),
        listSecretariatNotifications(),
      ])
      setItems(workItems)
      setStaff(members.filter((member) => member.account_active))
      setNotifications(inbox)
      setRequestId((current) => current && workItems.some((item) => item.request_id === current)
        ? current
        : workItems.find((item) => !item.work_item_id)?.request_id || workItems[0]?.request_id || '')
      setAssigneeId((current) => current && members.some((member) => member.user_id === current && member.account_active)
        ? current
        : members.find((member) => member.account_active)?.user_id || '')
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Chargement du secrétariat impossible.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { queueMicrotask(() => void refresh()) }, [refresh])

  const counts = useMemo(() => ({
    total: items.length,
    unassigned: items.filter((item) => !item.work_item_id).length,
    inProgress: items.filter((item) => item.work_status === 'IN_PROGRESS').length,
    completed: items.filter((item) => item.work_status === 'COMPLETED').length,
    unread: notifications.filter((item) => !item.read_at).length,
  }), [items, notifications])

  const visibleItems = useMemo(() => {
    const term = search.trim().toLocaleLowerCase('fr')
    return items.filter((item) => {
      const matchesFilter = filter === 'ALL'
        || (filter === 'UNASSIGNED' && !item.work_item_id)
        || item.work_status === filter
      const haystack = [
        item.student_first_name, item.student_last_name, item.assigned_email,
        documentLabels[item.document_type] || item.document_type, item.request_status,
      ].join(' ').toLocaleLowerCase('fr')
      return matchesFilter && (!term || haystack.includes(term))
    })
  }, [filter, items, search])

  async function assign(event: FormEvent) {
    event.preventDefault()
    if (!requestId || !assigneeId) return
    setBusy(true); setError(''); setMessage('')
    try {
      await assignSecretariatRequest(requestId, {
        assigned_to: assigneeId,
        due_at: dueAt ? new Date(dueAt).toISOString() : undefined,
        notes: notes.trim() || undefined,
      })
      setMessage('Dossier affecté. Le responsable recevra une notification dans EduNova.')
      setNotes(''); setDueAt('')
      await refresh()
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Affectation impossible.')
    } finally { setBusy(false) }
  }

  async function changeStatus(item: SecretariatWorkItem) {
    const next = item.work_status === 'OPEN' ? 'IN_PROGRESS'
      : item.work_status === 'IN_PROGRESS' && ['ISSUED', 'REJECTED'].includes(item.request_status) ? 'COMPLETED'
      : null
    if (!next) return
    setBusy(true); setError(''); setMessage('')
    try {
      await updateSecretariatWorkStatus(item.request_id, next)
      setMessage(next === 'COMPLETED' ? 'Suivi clôturé.' : 'Le dossier est maintenant en cours de traitement.')
      await refresh()
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Mise à jour impossible.')
    } finally { setBusy(false) }
  }

  async function markRead(id: string) {
    try {
      await markSecretariatNotificationRead(id)
      await refresh()
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Notification impossible à marquer comme lue.')
    }
  }

  return <main className="secretariat-workflow">
    <header className="secretariat-workflow__header">
      <div>
        <p className="secretariat-workflow__eyebrow">Administration · Secrétariat</p>
        <h1>File du secrétariat</h1>
        <p>Les demandes sont regroupées ici. Affectez un responsable, puis suivez le traitement jusqu’à la délivrance du document.</p>
      </div>
      <button type="button" className="secretariat-workflow__secondary" disabled={loading || busy} onClick={() => void refresh()}>Actualiser</button>
    </header>

    {error ? <p className="secretariat-workflow__error" role="alert">{error}</p> : null}
    {message ? <p className="secretariat-workflow__success" role="status">{message}</p> : null}

    <section className="secretariat-workflow__metrics" aria-label="Résumé de la file">
      <article><span>Demandes</span><strong>{counts.total}</strong></article>
      <article><span>À affecter</span><strong>{counts.unassigned}</strong></article>
      <article><span>En cours</span><strong>{counts.inProgress}</strong></article>
      <article><span>Clôturées</span><strong>{counts.completed}</strong></article>
    </section>

    <section className="secretariat-workflow__queue" aria-labelledby="secretariat-queue-title">
      <div className="secretariat-workflow__queue-heading">
        <div><h2 id="secretariat-queue-title">Demandes à traiter</h2><p>Recherchez un élève ou filtrez les dossiers par état.</p></div>
        <span className="secretariat-workflow__counter">{visibleItems.length} / {items.length}</span>
      </div>
      <div className="secretariat-workflow__filters">
        <label className="secretariat-workflow__search">Rechercher<input type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Nom de l’élève, responsable…" /></label>
        <label>Afficher<select value={filter} onChange={(event) => setFilter(event.target.value as QueueFilter)}>
          <option value="ALL">Toutes les demandes</option>
          <option value="UNASSIGNED">Non affectées</option>
          <option value="OPEN">À traiter</option>
          <option value="IN_PROGRESS">En cours</option>
          <option value="COMPLETED">Clôturées</option>
        </select></label>
      </div>

      {loading ? <p className="secretariat-workflow__empty">Chargement des demandes…</p>
        : visibleItems.length ? <div className="secretariat-workflow__list">{visibleItems.map((item) => <article key={item.request_id}>
          <div className="secretariat-workflow__item-main">
            <strong>{item.student_first_name} {item.student_last_name}</strong>
            <span>{documentLabels[item.document_type] || item.document_type}</span>
            <small>Demande : {requestStatusLabels[item.request_status] || item.request_status}</small>
            <small>{item.assigned_email ? `Responsable : ${item.assigned_email}` : 'À affecter'}</small>
            {item.due_at ? <small>Échéance : {new Date(item.due_at).toLocaleString('fr-FR')}</small> : null}
            {item.notes ? <small>Consigne : {item.notes}</small> : null}
          </div>
          <div className="secretariat-workflow__item-actions">
            <span className={`secretariat-workflow__status secretariat-workflow__status--${(item.work_status || 'UNASSIGNED').toLowerCase()}`}>{item.work_status ? workStatusLabels[item.work_status] : 'Non affecté'}</span>
            {item.work_status === 'OPEN' ? <button type="button" disabled={busy} onClick={() => void changeStatus(item)}>Démarrer</button> : null}
            {item.work_status === 'IN_PROGRESS' && ['ISSUED', 'REJECTED'].includes(item.request_status)
              ? <button type="button" disabled={busy} onClick={() => void changeStatus(item)}>Clôturer le suivi</button> : null}
            {item.work_status !== 'COMPLETED' ? <button type="button" className="secretariat-workflow__text-button" onClick={() => { setRequestId(item.request_id); const panel = document.getElementById('secretariat-assignment') as HTMLDetailsElement | null; if (panel) { panel.open = true; panel.scrollIntoView?.({ behavior: 'smooth', block: 'center' }) } }}>Affecter / modifier</button> : null}
          </div>
        </article>)}</div>
        : <p className="secretariat-workflow__empty">{items.length ? 'Aucun dossier ne correspond à votre recherche.' : 'Aucune demande dans la file pour le moment.'}</p>}
    </section>

    <details className="secretariat-workflow__assignment" id="secretariat-assignment">
      <summary>Affecter ou réaffecter un dossier</summary>
      <form onSubmit={assign}>
        <label>Dossier administratif<select required value={requestId} onChange={(event) => setRequestId(event.target.value)}>
          <option value="">Sélectionner un dossier</option>{items.filter((item) => item.work_status !== 'COMPLETED').map((item) =>
            <option key={item.request_id} value={item.request_id}>{item.student_first_name} {item.student_last_name} · {documentLabels[item.document_type] || item.document_type}</option>)}
        </select></label>
        <label>Responsable<select required value={assigneeId} onChange={(event) => setAssigneeId(event.target.value)}>
          <option value="">Sélectionner un membre actif</option>{staff.map((member) =>
            <option key={member.user_id} value={member.user_id}>{member.email} · {member.role}</option>)}
        </select></label>
        <div className="secretariat-workflow__two-col">
          <label>Échéance (facultative)<input type="datetime-local" value={dueAt} onChange={(event) => setDueAt(event.target.value)} /></label>
          <label>Consigne interne (facultative)<textarea maxLength={1000} value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Précision utile pour le responsable…" /></label>
        </div>
        <button disabled={busy || !requestId || !assigneeId || !staff.length}>Enregistrer l’affectation</button>
        {!staff.length ? <p className="secretariat-workflow__hint">Aucun membre actif n’est disponible. Activez d’abord un compte dans la gestion du personnel.</p> : null}
      </form>
    </details>

    <details className="secretariat-workflow__notifications">
      <summary>Notifications internes <span>{counts.unread} non lue(s)</span></summary>
      {notifications.length ? <div>{notifications.map((notification) => <article key={notification.id}>
        <div><strong>{notification.title}</strong><p>{notification.body}</p><small>{new Date(notification.created_at).toLocaleString('fr-FR')}</small></div>
        {notification.read_at ? <span className="secretariat-workflow__read">Lue</span> : <button type="button" className="secretariat-workflow__secondary" onClick={() => void markRead(notification.id)}>Marquer comme lue</button>}
      </article>)}</div> : <p className="secretariat-workflow__empty">Aucune notification pour le moment.</p>}
    </details>
    <p className="secretariat-workflow__footnote">Les notifications sont internes à EduNova. Aucun e-mail ou SMS externe n’est envoyé automatiquement. Les échéances restent facultatives et doivent suivre la politique de votre établissement.</p>
  </main>
}
