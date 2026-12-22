import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ApiError, apiRequest } from '../../../shared/api/client'

export default function ActivateStudentPage() {
  const navigate = useNavigate()
  const token = useMemo(() => {
    const fragment = window.location.hash.replace(/^#/, '')
    return new URLSearchParams(fragment).get('token') ?? ''
  }, [])
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [passwordConfirmation, setPasswordConfirmation] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()
  const [activated, setActivated] = useState(false)

  async function activate() {
    if (!token) {
      setError("Le lien d'activation ne contient aucun jeton.")
      return
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError('Saisissez une adresse e-mail valide.')
      return
    }
    if (password.length < 8 || password.length > 128) {
      setError('Le mot de passe doit contenir entre 8 et 128 caractères.')
      return
    }
    if (password !== passwordConfirmation) {
      setError('Les mots de passe ne correspondent pas.')
      return
    }
    setBusy(true)
    setError(undefined)
    try {
      await apiRequest('/student-account/activate', {
        method: 'POST',
        authenticated: false,
        body: JSON.stringify({ token, email: email.trim().toLowerCase(), password }),
      })
      setActivated(true)
    } catch (cause) {
      setError(
        cause instanceof ApiError && cause.status === 403
          ? 'Cette adresse est déjà utilisée ou les identifiants sont incorrects. Essayez avec le compte correspondant à cette adresse.'
          : cause instanceof ApiError && cause.status === 409
            ? cause.message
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
          <p>Connectez-vous avec <strong>{email.trim().toLowerCase()}</strong> pour ouvrir votre espace élève.</p>
          <button type="button" onClick={() => navigate('/login', { state: { studentActivation: { email: email.trim().toLowerCase() } } })}>Se connecter</button>
        </>
      ) : (
        <>
          <p>Créez votre accès élève avec une adresse e-mail et un mot de passe. Votre invitation reliera automatiquement ce compte à votre établissement.</p>
          {!token ? <p role="alert">Jeton d’activation manquant dans le lien.</p> : null}
          {error ? <p role="alert">{error}</p> : null}
          <form onSubmit={(event) => { event.preventDefault(); void activate() }}>
            <label htmlFor="student-activation-email">Adresse e-mail</label>
            <input id="student-activation-email" type="email" autoComplete="email" required maxLength={254} value={email} onChange={(event) => setEmail(event.target.value)} />
            <label htmlFor="student-activation-password">Créer un mot de passe</label>
            <input id="student-activation-password" type="password" autoComplete="new-password" required minLength={8} maxLength={128} value={password} onChange={(event) => setPassword(event.target.value)} />
            <label htmlFor="student-activation-confirm-password">Confirmer le mot de passe</label>
            <input id="student-activation-confirm-password" type="password" autoComplete="new-password" required minLength={8} maxLength={128} value={passwordConfirmation} onChange={(event) => setPasswordConfirmation(event.target.value)} />
            <button type="submit" disabled={busy || !token}>
              {busy ? 'Activation en cours…' : 'Créer mon accès élève'}
            </button>
          </form>
        </>
      )}
    </main>
  )
}
