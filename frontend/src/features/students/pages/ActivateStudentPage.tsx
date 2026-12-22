import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ApiError, apiRequest } from '../../../shared/api/client'
import './ActivateStudentPage.css'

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
    <main className="student-activation-page">
      <section className="student-activation-card" aria-labelledby="student-activation-title">
        <header className="student-activation-card__header">
          <p className="student-activation-card__brand">EduNova</p>
          <h1 id="student-activation-title">Activez votre espace élève</h1>
          <p>Une dernière étape pour consulter vos résultats, vos frais scolaires et les informations de votre établissement.</p>
        </header>
      {activated ? (
        <div className="student-activation-success" role="status">
          <span className="student-activation-success__mark" aria-hidden="true">✓</span>
          <h2>Votre accès est prêt</h2>
          <p>Votre compte est associé à votre dossier scolaire. Connectez-vous avec <strong>{email.trim().toLowerCase()}</strong> pour ouvrir votre espace.</p>
          <button className="student-activation-button" type="button" onClick={() => navigate('/login', { state: { studentActivation: { email: email.trim().toLowerCase() } } })}>Se connecter</button>
        </div>
      ) : (
        <>
          <p className="student-activation-card__intro">Créez votre accès avec votre adresse e-mail et un mot de passe. L’invitation reliera automatiquement ce compte à votre établissement.</p>
          {!token ? <p className="student-activation-message student-activation-message--error" role="alert">Le lien d’activation est incomplet. Demandez une nouvelle invitation à votre établissement.</p> : null}
          {error ? <p className="student-activation-message student-activation-message--error" role="alert">{error}</p> : null}
          <form className="student-activation-form" onSubmit={(event) => { event.preventDefault(); void activate() }}>
            <label htmlFor="student-activation-email">Adresse e-mail
              <input id="student-activation-email" type="email" autoComplete="email" required maxLength={254} value={email} onChange={(event) => setEmail(event.target.value)} />
            </label>
            <label htmlFor="student-activation-password">Créer un mot de passe
              <input id="student-activation-password" type="password" autoComplete="new-password" required minLength={8} maxLength={128} value={password} onChange={(event) => setPassword(event.target.value)} aria-describedby="student-activation-password-help" />
              <span className="student-activation-form__hint" id="student-activation-password-help">8 caractères minimum</span>
            </label>
            <label htmlFor="student-activation-confirm-password">Confirmer le mot de passe
              <input id="student-activation-confirm-password" type="password" autoComplete="new-password" required minLength={8} maxLength={128} value={passwordConfirmation} onChange={(event) => setPasswordConfirmation(event.target.value)} />
            </label>
            <button className="student-activation-button" type="submit" disabled={busy || !token}>
              {busy ? 'Activation en cours…' : 'Créer mon accès élève'}
            </button>
          </form>
        </>
      )}
      </section>
    </main>
  )
}
