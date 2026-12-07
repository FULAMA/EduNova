import { useCallback, useEffect, useState } from 'react'
import { apiRequest, ApiError } from '../../../shared/api/client'
import { useCurrentUser } from '../../auth/components/useCurrentUser'

type AccountStatus = { status: 'NONE' | 'PENDING' | 'EXPIRED' | 'REVOKED' | 'ACTIVE'; login_identifier: string | null; expires_at: string | null }

export function StudentAccountPanel({ studentId }: { studentId: string }) {
  const currentUser = useCurrentUser()
  const [account, setAccount] = useState<AccountStatus>()
  const [activationUrl, setActivationUrl] = useState<string>()
  const [error, setError] = useState<string>()
  const [busy, setBusy] = useState(false)
  const refresh = useCallback(async () => {
    try { setAccount(await apiRequest(`/students/${studentId}/account`, { authenticated: true })); setError(undefined) }
    catch (cause) { setError(cause instanceof ApiError && cause.status === 403 ? 'La création de comptes élèves est réservée à ADMIN.' : 'État du compte indisponible.') }
  }, [studentId])
  useEffect(() => {
    let active = true
    apiRequest<AccountStatus>(`/students/${studentId}/account`, { authenticated: true })
      .then((result) => { if (active) { setAccount(result); setError(undefined) } })
      .catch((cause: unknown) => { if (active) setError(cause instanceof ApiError && cause.status === 403 ? 'La création de comptes élèves est réservée à ADMIN.' : 'État du compte indisponible.') })
    return () => { active = false }
  }, [studentId])

  if (currentUser.role !== 'ADMIN') return null

  async function invite() {
    setBusy(true); setError(undefined)
    try {
      const result = await apiRequest<{ token: string; expires_at: string }>(`/students/${studentId}/account/invitations`, { method: 'POST', authenticated: true })
      setActivationUrl(`${window.location.origin}/activate-student#token=${encodeURIComponent(result.token)}`)
      await refresh()
    } catch (cause) { setError(cause instanceof ApiError && cause.status === 403 ? 'Seul un ADMIN peut inviter cet élève.' : 'Invitation impossible. Vérifiez que la fiche élève est active.') }
    finally { setBusy(false) }
  }
  async function revoke() {
    setBusy(true)
    try { await apiRequest(`/students/${studentId}/account/invitations`, { method: 'DELETE', authenticated: true }); setActivationUrl(undefined); await refresh() }
    catch { setError('Révocation impossible.') } finally { setBusy(false) }
  }

  return <section className="student-detail-page__card" aria-labelledby="student-account-title">
    <header className="student-detail-page__card-header"><div><h2 id="student-account-title">Espace de connexion élève</h2><p>Compte individuel, remis en main propre par l’établissement.</p></div></header>
    {account ? <p>État : <strong>{({ NONE: 'Non créé', PENDING: 'Invitation en attente', EXPIRED: 'Invitation expirée', REVOKED: 'Invitation annulée', ACTIVE: 'Actif' } as const)[account.status]}</strong>{account.login_identifier ? <> · Identifiant : <strong>{account.login_identifier}</strong></> : null}</p> : null}
    {activationUrl ? <div role="status"><p>Remettez ce lien directement à l’élève, en présence d’un membre de l’établissement. Il est à usage unique et n’est affiché qu’ici.</p><input aria-label="Lien d’activation à remettre à l’élève" readOnly value={activationUrl} onFocus={(event) => event.currentTarget.select()} /></div> : null}
    {error ? <p role="alert">{error}</p> : null}
    {account?.status === 'ACTIVE' ? null : <button type="button" disabled={busy} onClick={() => void invite()}>{busy ? 'Création…' : account?.status === 'PENDING' ? 'Réémettre une invitation' : 'Créer une invitation'}</button>}
    {account?.status === 'PENDING' ? <button type="button" disabled={busy} onClick={() => void revoke()}>Annuler l’invitation</button> : null}
  </section>
}
