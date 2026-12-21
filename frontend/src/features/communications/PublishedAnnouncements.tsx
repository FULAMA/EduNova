import { useEffect, useState } from 'react'

import { listPublishedAnnouncements, type Announcement } from './announcements.service'
import './PublishedAnnouncements.css'

export default function PublishedAnnouncements() {
  const [items, setItems] = useState<Announcement[]>([])
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading')
  const [retryVersion, setRetryVersion] = useState(0)

  useEffect(() => {
    let active = true
    void listPublishedAnnouncements()
      .then((loaded) => {
        if (!active) return
        setItems(loaded)
        setStatus('ready')
      })
      .catch(() => {
        if (active) setStatus('error')
      })
    return () => { active = false }
  }, [retryVersion])

  if (status === 'ready' && items.length === 0) return null

  return (
    <section className="published-announcements" aria-labelledby="published-announcements-title" aria-busy={status === 'loading'}>
      <h2 id="published-announcements-title">Informations de l’établissement</h2>
      {status === 'loading' ? <p role="status" aria-live="polite">Chargement des annonces…</p> : null}
      {status === 'error' ? (
        <div role="status">
          <p>Les annonces ne sont pas disponibles pour le moment.</p>
          <button type="button" onClick={() => setRetryVersion((version) => version + 1)}>Réessayer</button>
        </div>
      ) : null}
      {status === 'ready' ? (
        <ul>
          {items.map((item) => (
            <li key={item.id}>
              <article>
                <h3>{item.title}</h3>
                <p>{item.body}</p>
                {item.published_at ? <p className="published-announcements__date">Publié le {new Date(item.published_at).toLocaleDateString('fr-FR')}</p> : null}
              </article>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  )
}
