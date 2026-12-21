import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import { ApiError } from '../../shared/api/client'
import { PageHeader } from '../../shared/components/PageHeader/PageHeader'
import {
  archiveAnnouncement,
  createAnnouncement,
  listAnnouncements,
  publishAnnouncement,
  type Announcement,
  type AnnouncementAudience,
} from './announcements.service'
import './CommunicationsPage.css'

const audienceLabels: Record<AnnouncementAudience, string> = {
  ALL: 'Tout le monde',
  PARENTS: 'Parents',
  TEACHERS: 'Enseignants',
  STUDENTS: 'Élèves',
}

const statusLabels: Record<Announcement['status'], string> = {
  DRAFT: 'Brouillon',
  PUBLISHED: 'Publiée dans les portails',
  ARCHIVED: 'Archivée',
}

function dateLabel(value: string | null): string {
  if (!value) return '—'
  return new Date(value).toLocaleString('fr-FR', { dateStyle: 'medium', timeStyle: 'short' })
}

function errorLabel(cause: unknown): string {
  if (cause instanceof ApiError && cause.status === 401) return 'Votre session a expiré. Reconnectez-vous puis réessayez.'
  if (cause instanceof ApiError && cause.status === 403) return 'La gestion des annonces est réservée à la direction et à l’administration.'
  return cause instanceof ApiError ? cause.message : 'Les annonces sont indisponibles pour le moment.'
}

export default function CommunicationsPage() {
  const [items, setItems] = useState<Announcement[]>([])
  const [title, setTitle] = useState('')
  const [body, setBody] = useState('')
  const [audience, setAudience] = useState<AnnouncementAudience>('ALL')
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [savingDraft, setSavingDraft] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const refresh = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      setItems(await listAnnouncements())
    } catch (cause) {
      setError(errorLabel(cause))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void refresh() }, [refresh])

  async function saveDraft(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (savingDraft || !title.trim() || !body.trim()) return
    setSavingDraft(true)
    setError('')
    setNotice('')
    try {
      await createAnnouncement({ title: title.trim(), body: body.trim(), audience })
      setTitle('')
      setBody('')
      setNotice('Brouillon enregistré. Relisez-le dans la liste avant de le publier.')
      await refresh()
    } catch (cause) {
      setError(errorLabel(cause))
    } finally {
      setSavingDraft(false)
    }
  }

  async function changeStatus(item: Announcement, action: 'publish' | 'archive') {
    if (busyId) return
    setBusyId(item.id)
    setError('')
    setNotice('')
    try {
      if (action === 'publish') await publishAnnouncement(item.id)
      else await archiveAnnouncement(item.id)
      setNotice(action === 'publish' ? 'Annonce publiée dans les portails concernés.' : 'Annonce archivée.')
      await refresh()
    } catch (cause) {
      setError(errorLabel(cause))
    } finally {
      setBusyId(null)
    }
  }

  return (
    <main className="communications-page">
      <PageHeader
        title="Annonces"
        titleId="communications-title"
        eyebrow="Communication de l’établissement"
        description="Rédigez une information, choisissez son public, puis publiez-la dans les portails."
      />

      <p className="communications-page__note">La publication rend l’annonce visible dans EduNova. Elle n’envoie pas automatiquement de SMS ou d’e-mail.</p>
      {error ? <p className="communications-page__error" role="alert">{error}</p> : null}
      {notice ? <p className="communications-page__notice" role="status">{notice}</p> : null}

      <section className="communications-page__card" aria-labelledby="announcement-create-title">
        <h2 id="announcement-create-title">Rédiger une annonce</h2>
        <form onSubmit={saveDraft}>
          <label>
            Titre
            <input required maxLength={160} value={title} onChange={(event) => setTitle(event.target.value)} />
          </label>
          <label>
            Message
            <textarea required maxLength={5000} rows={5} value={body} onChange={(event) => setBody(event.target.value)} />
          </label>
          <label>
            Destinataires
            <select value={audience} onChange={(event) => setAudience(event.target.value as AnnouncementAudience)}>
              {Object.entries(audienceLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <button type="submit" disabled={savingDraft || !title.trim() || !body.trim()}>
            {savingDraft ? 'Enregistrement…' : 'Enregistrer le brouillon'}
          </button>
        </form>
      </section>

      <section className="communications-page__list" aria-labelledby="announcement-list-title" aria-busy={loading || busyId !== null}>
        <div className="communications-page__list-heading">
          <h2 id="announcement-list-title">Annonces de l’établissement</h2>
          <button type="button" onClick={() => void refresh()} disabled={loading}>Actualiser</button>
        </div>
        {loading ? <p role="status" aria-live="polite">Chargement des annonces…</p> : null}
        {!loading && items.length === 0 && !error ? <p role="status">Aucune annonce pour le moment.</p> : null}
        <ul>
          {items.map((item) => (
            <li className="communications-page__item" key={item.id}>
              <div className="communications-page__item-heading">
                <div>
                  <h3>{item.title}</h3>
                  <p>{audienceLabels[item.audience]} · {statusLabels[item.status]}</p>
                </div>
                <p>{item.status === 'DRAFT' ? `Créée le ${dateLabel(item.created_at)}` : item.status === 'PUBLISHED' ? `Publiée le ${dateLabel(item.published_at)}` : `Archivée le ${dateLabel(item.archived_at)}`}</p>
              </div>
              <p className="communications-page__body">{item.body}</p>
              {item.status === 'DRAFT' ? (
                <button type="button" disabled={busyId !== null} onClick={() => void changeStatus(item, 'publish')}>Publier dans le portail</button>
              ) : item.status === 'PUBLISHED' ? (
                <button type="button" className="communications-page__secondary" disabled={busyId !== null} onClick={() => void changeStatus(item, 'archive')}>Archiver</button>
              ) : null}
            </li>
          ))}
        </ul>
      </section>
    </main>
  )
}
