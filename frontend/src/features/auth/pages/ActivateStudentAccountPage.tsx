import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { ApiError } from '../../../shared/api/client'
import { activateStudentAccount } from '../services/auth.service'

export default function ActivateStudentAccountPage() {
  const [activationToken, setActivationToken] = useState(() => new URLSearchParams(window.location.hash.slice(1)).get('token') ?? '')
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [identifier, setIdentifier] = useState<string>()
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (activationToken) window.history.replaceState(null, '', '/activate-student')
  }, [activationToken])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(undefined)
    if (password !== confirmation) { setError('Les mots de passe ne correspondent pas.'); return }
    setBusy(true)
    try {
      const result = await activateStudentAccount(activationToken, password)
      setIdentifier(result.login_identifier)
      setActivationToken('')
    } catch (cause) {
      setError(cause instanceof ApiError && cause.status === 400 ? cause.message : 'Activation impossible. Demandez à l’établissement de vérifier votre invitation.')
    } finally { setBusy(false) }
  }

  return <main className="login-page"><section className="login-card" aria-labelledby="activation-title">
    <div className="login-card__header"><p className="login-card__eyebrow">EduNova</p><h1 id="activation-title">Activer mon espace élève</h1>
      <p className="login-card__description">Créez le mot de passe de votre compte individuel. Votre responsable conserve son propre compte.</p></div>
    {identifier ? <div role="status"><p>Votre espace est activé. Conservez cet identifiant :</p><strong>{identifier}</strong><p>Vous pourrez l’utiliser avec votre mot de passe pour vous connecter.</p><Link to="/login">Aller à la connexion</Link></div>
      : activationToken ? <form className="login-form" onSubmit={(event) => void submit(event)}>
        <label className="login-form__label">Nouveau mot de passe<input type="password" autoComplete="new-password" minLength={8} required value={password} onChange={(event) => setPassword(event.target.value)} /></label>
        <label className="login-form__label">Confirmer le mot de passe<input type="password" autoComplete="new-password" minLength={8} required value={confirmation} onChange={(event) => setConfirmation(event.target.value)} /></label>
        {error ? <p role="alert" className="login-form__error">{error}</p> : null}
        <button className="login-form__submit" type="submit" disabled={busy}>{busy ? 'Activation…' : 'Activer mon compte'}</button>
      </form> : <p role="alert">Le lien d’activation est absent. Contactez l’administration de votre établissement.</p>}
  </section></main>
}
