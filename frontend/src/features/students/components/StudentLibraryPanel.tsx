import { useState, type FormEvent } from 'react'

import { ApiError } from '../../../shared/api/client'
import { searchStudentBooks, type StudentBook } from '../services/student-library.service'

import './StudentLibraryPanel.css'

function messageFor(error: unknown): string {
  if (error instanceof ApiError && error.status === 429) return 'Attendez un instant avant de lancer une autre recherche.'
  if (error instanceof ApiError && error.status === 503) return 'Le catalogue externe est momentanément indisponible. Vos données scolaires restent accessibles.'
  return 'La recherche de livres n’a pas abouti. Réessayez plus tard.'
}

export default function StudentLibraryPanel() {
  const [query, setQuery] = useState('')
  const [books, setBooks] = useState<StudentBook[]>([])
  const [provider, setProvider] = useState('Open Library')
  const [status, setStatus] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const [error, setError] = useState('')

  async function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const normalized = query.trim()
    if (normalized.length < 2) return
    setStatus('loading')
    setError('')
    try {
      const result = await searchStudentBooks(normalized)
      setBooks(result.items)
      setProvider(result.provider)
      setStatus('ready')
    } catch (reason) {
      setBooks([])
      setError(messageFor(reason))
      setStatus('error')
    }
  }

  return (
    <section className="student-library" aria-labelledby="student-library-title">
      <div className="student-library__heading">
        <div><p className="student-library__eyebrow">Ressources de lecture</p><h2 id="student-library-title">Bibliothèque ouverte</h2></div>
        <span aria-hidden="true">📚</span>
      </div>
      <p className="student-library__description">Recherchez des livres dans le catalogue public Open Library. La disponibilité du texte intégral et les droits dépendent de la fiche source.</p>
      <form className="student-library__search" onSubmit={(event) => void search(event)}>
        <label htmlFor="student-book-query">Titre, auteur ou sujet</label>
        <div><input id="student-book-query" value={query} minLength={2} maxLength={100} onChange={(event) => setQuery(event.target.value)} placeholder="Ex. sciences, littérature…" required /><button type="submit" disabled={status === 'loading' || query.trim().length < 2}>{status === 'loading' ? 'Recherche…' : 'Rechercher'}</button></div>
      </form>
      {status === 'error' ? <p className="student-library__error" role="alert">{error}</p> : null}
      {status === 'ready' && books.length === 0 ? <p className="student-library__state" role="status">Aucun livre trouvé pour cette recherche.</p> : null}
      {status === 'ready' && books.length > 0 ? (
        <div className="student-library__results" aria-live="polite">
          {books.map((book) => (
            <article className="student-library__book" key={book.provider_id}>
              {book.cover_url ? <img src={book.cover_url} alt="" loading="lazy" /> : <div className="student-library__cover-placeholder" aria-hidden="true">Livre</div>}
              <div className="student-library__book-copy">
                <h3>{book.title}</h3>
                <p>{book.authors.length ? book.authors.join(', ') : 'Auteur non renseigné'}{book.first_publish_year ? ` · ${book.first_publish_year}` : ''}</p>
                <p className="student-library__availability">{book.has_fulltext ? 'Accès numérique référencé par le catalogue' : 'Consulter les options sur la fiche source'}</p>
                <a href={book.source_url} target="_blank" rel="noreferrer">Voir la fiche sur {provider}<span className="sr-only"> (nouvel onglet)</span></a>
              </div>
            </article>
          ))}
        </div>
      ) : null}
      <p className="student-library__attribution">Catalogue fourni par <a href="https://openlibrary.org/" target="_blank" rel="noreferrer">Open Library</a>. EduNova ne stocke pas les livres et n’en garantit pas l’accès.</p>
    </section>
  )
}
