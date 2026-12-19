import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ApiError, apiRequest } from '../../../shared/api/client'

export default function ActivateStudentPage() {
  const navigate = useNavigate()
  const token = useMemo(() => {
    const fragment = window.location.hash.replace(/^#/, '')
    return new URLSearchParams(fragment).get('token') ?? ''
  }, [])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()
  const [activated, setActivated] = useState(false)

  async function activate() {
    if (!token) {
      setError("Le lien d'activation ne contient aucun jeton.")
      return
    }
    setBusy(true)
    setError(undefined)
    try {
      await apiRequest('/student-account/activate', {
        method: 'POST',
        authenticated: true,
        body: JSON.stringify({ token }),
      })
      setActivated(true)
    } catch (cause) {
      setError(
        cause instanceof ApiError && cause.status === 403
          ? "Ce compte n'est pas un compte élève autorisé pour cet établissement."
          : "Activation impossible. Le lien a peut-être expiré, été révoqué ou déjà utilisé.",
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <main style={{ maxWidth: 520, margin: '10vh auto', padding: 24 }}>
      <h1>Activation de l’espace élève</h1>
      {activated ? (
        <>
          <p role="status">Votre compte est maintenant associé à votre dossier scolaire.</p>
          <button type="button" onClick={() => navigate('/app/student-portal')}>Accéder à mon portail</button>
        </>
      ) : (
        <>
          <p>Connectez-vous avec le compte élève remis par votre établissement, puis confirmez l’activation de votre dossier.</p>
          {!token ? <p role="alert">Jeton d’activation manquant dans le lien.</p> : null}
          {error ? <p role="alert">{error}</p> : null}
          <button type="button" disabled={busy || !token} onClick={() => void activate()}>
            {busy ? 'Vérification en cours…' : 'Activer mon compte'}
          </button>
        </>
      )}
    </main>
  )
}
