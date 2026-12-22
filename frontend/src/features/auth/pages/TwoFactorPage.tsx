import type { FormEvent } from 'react'
import { useState, useEffect } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import { verifyLoginTwoFactor, type VerifyLoginTwoFactorResponse } from '../services/auth.service'
import { saveSession } from '../services/auth.storage'
import { describeAuthError } from '../../../shared/api/client.errors'

/**
 * TwoFactorPage - Page de validation 2FA
 * 
 * Cette page est affichée après une authentification réussie
 * lorsque le 2FA est requis pour l'utilisateur.
 * 
 * Elle permet de saisir le code TOTP et appelle POST /auth/2fa/login
 * pour obtenir les tokens ordinaires.
 */
export default function TwoFactorPage() {
  const navigate = useNavigate()
  const location = useLocation()

  // Récupérer les données passées depuis LoginPage ou TenantSelectionPage
  const state = location.state as {
    email?: string
    twoFactorToken?: string
    tenantSelectionToken?: string | null
    tenantId?: string
    from?: { pathname?: string }
  } | null

  const [code, setCode] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Données par défaut si pas de state
  const email = state?.email || ''
  const twoFactorToken = state?.twoFactorToken || ''

  // Redirection si pas de token 2FA
  useEffect(() => {
    if (!twoFactorToken) {
      navigate('/login', { replace: true })
    }
  }, [twoFactorToken, navigate])

  if (!twoFactorToken) {
    return null
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)

    if (!code || code.length !== 6) {
      setError('Veuillez saisir un code à 6 chiffres')
      return
    }

    setIsSubmitting(true)

    try {
      const response: VerifyLoginTwoFactorResponse = await verifyLoginTwoFactor(
        twoFactorToken,
        code,
      )

      // Sauvegarde de la session
      saveSession({
        accessToken: response.access_token,
        refreshToken: response.refresh_token,
        email: email,
        tenantId: state?.tenantId ?? '',
      })

      // Retour vers l’espace demandé avant la connexion, si nécessaire.
      navigate(state?.from?.pathname ?? '/', { replace: true })

    } catch (err) {
      const error = describeAuthError(err)
      const normalizedMessage = error.message.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
      const lockedOut = error.status === 429 || normalizedMessage.includes('tentatives')
      const expired = normalizedMessage.includes('token 2fa') || normalizedMessage.includes('consomme')
      setError(lockedOut
        ? 'Trop de codes incorrects. Recommencez la connexion pour obtenir un nouveau code.'
        : expired
          ? 'Cette vérification a expiré. Recommencez la connexion pour recevoir un nouveau code.'
          : error.message)
      
      // Nettoyage du code en cas d'erreur
      setCode('')
      
    } finally {
      setIsSubmitting(false)
    }
  }

  // Formatage automatique du code (6 chiffres max)
  function handleCodeChange(value: string) {
    const numericValue = value.replace(/\D/g, '').slice(0, 6)
    setCode(numericValue)
  }

  return (
    <main className="two-factor-page">
      <div className="two-factor-page__container">
        <div className="two-factor-page__card">
          <header className="two-factor-page__header">
            <p className="two-factor-page__eyebrow">Sécurité du compte · étape 2 sur 2</p>
            <h1 id="two-factor-title" className="two-factor-page__title">Vérification à deux facteurs</h1>
          </header>
          
          <p className="two-factor-page__description">
            Saisissez le code affiché dans l’application d’authentification associée à votre compte.
          </p>
          
          <p className="two-factor-page__email">
            Connecté en tant que : <strong>{email}</strong>
          </p>

          {error && (
            <div id="code-error" className="two-factor-page__error" role="alert" aria-live="assertive">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="two-factor-page__form" aria-busy={isSubmitting}>
            <div className="two-factor-page__code-container">
              <label htmlFor="code" className="two-factor-page__code-label">
                Code à 6 chiffres
              </label>
              <input
                id="code"
                name="code"
                type="text"
                value={code}
                onChange={(e) => {
                  handleCodeChange(e.target.value)
                }}
                onPaste={(e) => {
                  const pasted = e.clipboardData.getData('text')
                  handleCodeChange(pasted)
                  e.preventDefault()
                }}
                inputMode="numeric"
                pattern="[0-9]*"
                autoComplete="one-time-code"
                autoFocus
                placeholder="123456"
                maxLength={6}
                className="two-factor-page__code-input"
                disabled={isSubmitting}
                aria-describedby={error ? 'code-error' : undefined}
              />
              <p className="two-factor-page__code-hint">
                Le code change régulièrement. Utilisez celui affiché actuellement.
              </p>
            </div>

            <button
              type="submit"
              disabled={isSubmitting || code.length !== 6}
              className="two-factor-page__submit"
            >
              {isSubmitting ? (
                <>
                  <span className="two-factor-page__spinner" />
                  Vérification en cours...
                </>
              ) : (
                'Valider et continuer'
              )}
            </button>
          </form>

          <div className="two-factor-page__footer">
            <button
              type="button"
              onClick={() => navigate('/login', { replace: true, state: state?.from ? { from: state.from } : undefined })}
              className="two-factor-page__cancel"
              disabled={isSubmitting}
            >
              Retour à la connexion
            </button>
          </div>
        </div>
      </div>
    </main>
  )
}
