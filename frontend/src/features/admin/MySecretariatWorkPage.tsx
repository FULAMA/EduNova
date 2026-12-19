import { useCallback, useEffect, useMemo, useState } from 'react'

import { ApiError } from '../../shared/api/client'
import {
  listMySecretariatWorkItems, listSecretariatNotifications, markSecretariatNotificationRead,
  updateSecretariatWorkStatus, type SecretariatNotification, type SecretariatWorkItem,
} from './secretariat.service'
import './MySecretariatWorkPage.css'

type WorkFilter = 'ALL' | 'OPEN' | 'IN_PROGRESS' | 'COMPLETED'

const pageLoadedAt = Date.now()

const documentLabels: Record<string, string> = {
  ENROLLMENT_CERTIFICATE: "Attestation d'inscription",
  SCHOOLING_CERTIFICATE: 'Certificat de scolarité',
}
const requestLabels: Record<string, string> = {
  PENDING: 'En attente de décision',
  APPROVED: 'Approuvé',
  REJECTED: 'Rejeté',
  ISSUED: 'Document délivré',
}
const workLabels: Record<string, string> = {
  OPEN: 'À démarrer',
  IN_PROGRESS: 'En cours',
  COMPLETED: 'Terminé',
}

function formatDate(value: string | null) {
  if (!value) return 'Non définie'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? 'Date invalide' : date.toLocaleString('fr-FR', {
    dateStyle: 'medium', timeStyle: 'short',
  })
}
function isOverdue(item: SecretariatWorkItem, now: number) {
  return Boolean(item.due_at && item.work_status !== 'COMPLETED'
    && new Date(item.due_at).getTime() < now)
}

export default function MySecretariatWorkPage() {
  const [items, setItems] = useState<SecretariatWorkItem[]>([])
  const [notifications, setNotifications] = useState<SecretariatNotification[]>([])
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState<WorkFilter>('ALL')
  const [search, setSearch] = useState('')

  const refresh = useCallback(async () => {
    setError('')
    try {
      const [work, inbox] = await Promise.all([
        listMySecretariatWorkItems(), listSecretariatNotifications(),
      ])
      setItems(work)
      setNotifications(inbox)
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Chargement de votre espace impossible.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { queueMicrotask(() => void refresh()) }, [refresh])

  const now = pageLoadedAt
  const overdueCount = items.filter((item) => isOverdue(item, now)).length
  const inProgressCount = items.filter((item) => item.work_status === 'IN_PROGRESS').length
  const openCount = items.filter((item) => item.work_status === 'OPEN').length
  const unreadCount = notifications.filter((notification) => !notification.read_at).length

  const visibleItems = useMemo(() => {
    const term = search.trim().toLocaleLowerCase('fr')
    return items
      .filter((item) => filter === 'ALL' || item.work_status === filter)
      .filter((item) => !term || [
        item.student_first_name, item.student_last_name, item.document_type,
        item.purpose, item.notes, item.request_status,
      ].some((value) => value?.toLocaleLowerCase('fr').includes(term)))
      .sort((a, b) => {
        const aOverdue = isOverdue(a, now)
        const bOverdue = isOverdue(b, now)
        if (aOverdue !== bOverdue) return aOverdue ? -1 : 1
        if (a.work_status === 'COMPLETED' && b.work_status !== 'COMPLETED') return 1
        if (b.work_status === 'COMPLETED' && a.work_status !== 'COMPLETED') return -1
        if (!a.due_at) return b.due_at ? 1 : 0
        if (!b.due_at) return -1
        return new Date(a.due_at).getTime() - new Date(b.due_at).getTime()
      })
  }, [filter, items, now, search])

  async function update(item: SecretariatWorkItem) {
    const next = item.work_status === 'OPEN' ? 'IN_PROGRESS'
      : item.work_status === 'IN_PROGRESS' && ['ISSUED', 'REJECTED'].includes(item.request_status)
        ? 'COMPLETED'
        : item.work_status === 'IN_PROGRESS' ? 'OPEN' : null
    if (!next) return
    setBusy(true)
    setError('')
    setMessage('')
    try {
      await updateSecretariatWorkStatus(item.request_id, next)
      setMessage(next === 'IN_PROGRESS' ? 'Le dossier est maintenant en cours de traitement.'
        : next === 'COMPLETED' ? 'Le suivi du dossier est clôturé.'
          : 'Le dossier a été remis en attente.')
      await refresh()
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Mise à jour impossible.')
    } finally {
      setBusy(false)
    }
  }

  async function markRead(id: string) {
    setBusy(true)
    setError('')
    try {
      await markSecretariatNotificationRead(id)
      await refresh()
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Notification impossible à marquer comme lue.')
    } finally {
      setBusy(false)
    }
  }

  return <main className="my-secretariat-work">
    <header className="my-secretariat-work__header">
      <div>
        <p className="my-secretariat-work__eyebrow">Espace professionnel</p>
        <h1>Mes tâches administratives</h1>
        <p>Votre file de travail personnelle : traitez les dossiers affectés et suivez leurs échéances.</p>
      </div>
      <button type="button" className="my-secretariat-work__refresh" onClick={() => void refresh()} disabled={busy || loading}>
        Actualiser
      </button>
    </header>

    {error ? <p className="my-secretariat-work__error" role="alert">{error}</p> : null}
    {message ? <p className="my-secretariat-work__success" role="status">{message}</p> : null}

    <section className="my-secretariat-work__metrics" aria-label="Résumé de mes tâches">
      <article><span>Dossiers affectés</span><strong>{items.length}</strong></article>
      <article><span>À démarrer</span><strong>{openCount}</strong></article>
      <article><span>En cours</span><strong>{inProgressCount}</strong></article>
      <article className={overdueCount ? 'my-secretariat-work__metric--alert' : ''}>
        <span>En retard</span><strong>{overdueCount}</strong>
      </article>
    </section>

    <section className="my-secretariat-work__panel" aria-labelledby="my-work-title">
      <div className="my-secretariat-work__section-heading">
        <div><h2 id="my-work-title">Mes dossiers</h2><p>Les urgences et échéances les plus proches apparaissent en premier.</p></div>
        <span className="my-secretariat-work__count">{visibleItems.length} / {items.length}</span>
      </div>
      <div className="my-secretariat-work__toolbar">
        <label className="my-secretariat-work__search">
          <span>Rechercher un dossier</span>
          <input type="search" value={search} onChange={(event) => setSearch(event.target.value)}
            placeholder="Nom de l'élève, document, consigne…" />
        </label>
        <label className="my-secretariat-work__filter">
          <span>Afficher</span>
          <select value={filter} onChange={(event) => setFilter(event.target.value as WorkFilter)}>
            <option value="ALL">Tous les dossiers</option>
            <option value="OPEN">À démarrer</option>
            <option value="IN_PROGRESS">En cours</option>
            <option value="COMPLETED">Terminés</option>
          </select>
        </label>
      </div>

      {loading ? <p className="my-secretariat-work__empty" role="status">Chargement de vos dossiers…</p>
        : visibleItems.length ? <div className="my-secretariat-work__list">
          {visibleItems.map((item) => {
            const overdue = isOverdue(item, now)
            const canClose = item.work_status === 'IN_PROGRESS'
              && ['ISSUED', 'REJECTED'].includes(item.request_status)
            return <article key={item.request_id} className={overdue ? 'my-secretariat-work__item--overdue' : ''}>
              <div className="my-secretariat-work__item-main">
                <div className="my-secretariat-work__item-title">
                  <strong>{item.student_first_name} {item.student_last_name}</strong>
                  <span className={'my-secretariat-work__status my-secretariat-work__status--' + (item.work_status || 'open').toLowerCase()}>
                    {workLabels[item.work_status || 'OPEN']}
                  </span>
                </div>
                <span className="my-secretariat-work__document">{documentLabels[item.document_type] || item.document_type}</span>
                <span className="my-secretariat-work__request-status">
                  Dossier source : {requestLabels[item.request_status] || item.request_status}
                </span>
                {item.purpose ? <p className="my-secretariat-work__purpose">Motif : {item.purpose}</p> : null}
                {item.notes ? <p className="my-secretariat-work__notes">Consigne : {item.notes}</p> : null}
                <div className="my-secretariat-work__meta">
                  <span className={overdue ? 'my-secretariat-work__due--overdue' : ''}>
                    {overdue ? 'En retard · ' : 'Échéance · '}{formatDate(item.due_at)}
                  </span>
                  <span>Demandé le {formatDate(item.requested_at)}</span>
                </div>
              </div>
              <div className="my-secretariat-work__actions">
                {item.work_status === 'OPEN' ? <button type="button" disabled={busy} onClick={() => void update(item)}>
                  Démarrer le traitement
                </button> : null}
                {item.work_status === 'IN_PROGRESS' ? <>
                  {canClose ? <button type="button" disabled={busy} onClick={() => void update(item)}>Clôturer le suivi</button>
                    : <button type="button" className="my-secretariat-work__secondary-action" disabled={busy}
                      onClick={() => void update(item)}>Remettre en attente</button>}
                  {!canClose ? <small>Clôture disponible après émission ou rejet du document.</small> : null}
                </> : null}
                {item.work_status === 'COMPLETED' ? <span className="my-secretariat-work__completed">Suivi terminé</span> : null}
              </div>
            </article>
          })}
        </div> : <div className="my-secretariat-work__empty">
          <strong>{items.length ? 'Aucun dossier ne correspond à ces critères.' : 'Aucun dossier ne vous est affecté.'}</strong>
          <p>{items.length ? 'Modifiez la recherche ou le filtre pour retrouver un dossier.' : 'Les nouveaux dossiers apparaîtront ici après leur affectation par le secrétariat.'}</p>
        </div>}
    </section>

    <section className="my-secretariat-work__panel" aria-labelledby="my-notifications-title">
      <div className="my-secretariat-work__section-heading">
        <div><h2 id="my-notifications-title">Mes notifications</h2><p>Informations internes liées à vos dossiers et à leur affectation.</p></div>
        <span className="my-secretariat-work__count">{unreadCount} non lue{unreadCount > 1 ? 's' : ''}</span>
      </div>
      {notifications.length ? <div className="my-secretariat-work__list">
        {notifications.map((notification) => <article key={notification.id} className={!notification.read_at ? 'my-secretariat-work__notification--unread' : ''}>
          <div className="my-secretariat-work__item-main">
            <strong>{notification.title}</strong>
            <span>{notification.body}</span>
            <small>{formatDate(notification.created_at)}</small>
          </div>
          {notification.read_at ? <span className="my-secretariat-work__read">Lue</span>
            : <button type="button" className="my-secretariat-work__secondary-action"
              disabled={busy} onClick={() => void markRead(notification.id)}>Marquer comme lue</button>}
        </article>)}
      </div> : <p className="my-secretariat-work__empty">Aucune notification pour le moment.</p>}
      <p className="my-secretariat-work__footnote">Ces notifications sont internes à EduNova. Aucun e-mail ni SMS externe n'est envoyé automatiquement.</p>
    </section>
  </main>
}

