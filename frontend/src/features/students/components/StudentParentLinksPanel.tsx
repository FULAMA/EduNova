import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { apiRequest } from '../../../shared/api/client'

type ParentLink = {
  parent_user_id: string
  relationship_type: 'FATHER' | 'MOTHER' | 'LEGAL_GUARDIAN'
  status: 'PENDING' | 'VERIFIED' | 'REVOKED' | 'REJECTED'
  is_primary: boolean
  created_at: string
}

export function StudentParentLinksPanel({ studentId }: { studentId: string }) {
  const [links, setLinks] = useState<ParentLink[]>([])
  const [parentUserId, setParentUserId] = useState('')
  const [relationshipType, setRelationshipType] = useState<ParentLink['relationship_type']>('LEGAL_GUARDIAN')
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading')
  const [message, setMessage] = useState('')

  const refresh = useCallback(async () => {
    setStatus('loading')
    try {
      setLinks(await apiRequest<ParentLink[]>(`/students/${encodeURIComponent(studentId)}/parent-links`, { authenticated: true }))
      setStatus('ready')
    } catch {
      setStatus('error')
    }
  }, [studentId])

  useEffect(() => { void refresh() }, [refresh])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setMessage('')
    try {
      await apiRequest(`/parent-links`, {
        method: 'POST',
        authenticated: true,
        body: JSON.stringify({
          parent_user_id: parentUserId,
          student_id: studentId,
          relationship_type: relationshipType,
        }),
      })
      setParentUserId('')
      setMessage('Lien créé et en attente de vérification.')
      await refresh()
    } catch (cause) {
      setMessage(cause instanceof Error ? cause.message : 'Impossible de créer le lien.')
    }
  }

  async function verify(parentId: string) {
    setMessage('')
    try {
      await apiRequest(`/parent-links/${encodeURIComponent(parentId)}/${encodeURIComponent(studentId)}/verify`, {
        method: 'POST',
        authenticated: true,
      })
      setMessage('Lien vérifié.')
      await refresh()
    } catch (cause) {
      setMessage(cause instanceof Error ? cause.message : 'Impossible de vérifier le lien.')
    }
  }

  async function revoke(parentId: string) {
    setMessage('')
    try {
      await apiRequest(`/parent-links/${encodeURIComponent(parentId)}/${encodeURIComponent(studentId)}/revoke`, {
        method: 'POST',
        authenticated: true,
      })
      setMessage('Lien révoqué.')
      await refresh()
    } catch (cause) {
      setMessage(cause instanceof Error ? cause.message : 'Impossible de révoquer le lien.')
    }
  }

  return (
    <section className="student-detail-page__card" aria-labelledby="student-parent-links-title">
      <header className="student-detail-page__card-header">
        <div>
          <h2 id="student-parent-links-title">Responsables légaux</h2>
          <p>Création, vérification et révocation des liens parent-éleve.</p>
        </div>
      </header>
      {status === 'loading' ? <p aria-busy="true">Chargement des responsables…</p> : null}
      {status === 'error' ? <p role="alert">Les responsables ne sont pas disponibles.</p> : null}
      {status === 'ready' && links.length === 0 ? <p>Aucun responsable associé à cet élève.</p> : null}
      {status === 'ready' && links.length > 0 ? (
        <ul className="student-detail-page__list">
          {links.map((link) => (
            <li key={link.parent_user_id}>
              <div>
                <strong>{link.relationship_type}</strong>
                <p>{link.parent_user_id}</p>
                <p>{link.status}{link.is_primary ? ' · Responsable principal' : ''}</p>
              </div>
              {link.status !== 'VERIFIED' && link.status !== 'REVOKED' ? (
                <button type="button" onClick={() => void verify(link.parent_user_id)}>Vérifier</button>
              ) : null}
              {link.status !== 'REVOKED' ? (
                <button type="button" onClick={() => void revoke(link.parent_user_id)}>Révoquer</button>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
      <form onSubmit={(event) => void submit(event)}>
        <label>
          Identifiant utilisateur parent
          <input value={parentUserId} onChange={(event) => setParentUserId(event.target.value)} required />
        </label>
        <label>
          Relation
          <select value={relationshipType} onChange={(event) => setRelationshipType(event.target.value as ParentLink['relationship_type'])}>
            <option value="FATHER">Père</option>
            <option value="MOTHER">Mère</option>
            <option value="LEGAL_GUARDIAN">Responsable légal</option>
          </select>
        </label>
        <button type="submit">Associer</button>
      </form>
      {message ? <p role="status">{message}</p> : null}
    </section>
  )
}
