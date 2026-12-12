import { useState, type FormEvent } from 'react'

import { apiRequest } from '../../../shared/api/client'

import './StudentAccountPanel.css'

type StudentAccountPanelProps = {
  studentId: string
}

export function StudentAccountPanel({ studentId }: StudentAccountPanelProps) {
  const [userId, setUserId] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [linked, setLinked] = useState(false)

  async function linkAccount(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setPending(true)

    try {
      await apiRequest<{ status: string }>('/student-links', {
        method: 'POST',
        authenticated: true,
        body: JSON.stringify({ user_id: userId.trim(), student_id: studentId }),
      })
      setLinked(true)
      setUserId('')
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : 'Impossible d’associer le compte élève.')
    } finally {
      setPending(false)
    }
  }

  return (
    <section className="student-detail-page__card" aria-labelledby="student-account-title">
      <header className="student-detail-page__card-header">
        <h2 id="student-account-title">Compte élève</h2>
        <p>Associez le compte utilisateur de l’élève à son dossier.</p>
      </header>
      <form className="student-account-panel" onSubmit={(event) => void linkAccount(event)}>
        <label htmlFor="student-account-user-id">Identifiant UUID du compte utilisateur</label>
        <input
          id="student-account-user-id"
          name="user_id"
          required
          value={userId}
          onChange={(event) => {
            setUserId(event.target.value)
            setLinked(false)
            setError('')
          }}
          placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
        />
        <button type="submit" disabled={pending || !userId.trim()}>
          {pending ? 'Association en cours…' : 'Associer le compte'}
        </button>
        {linked ? <p role="status">Le compte utilisateur est associé à cet élève.</p> : null}
        {error ? <p role="alert">{error}</p> : null}
      </form>
    </section>
  )
}
