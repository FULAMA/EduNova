import { useCallback, useContext, useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import { CurrentUserContext } from '../auth/components/current-user.context'
import { ApiError } from '../../shared/api/client'
import { listStaffDirectory, type StaffMember } from './staff.service'
import {
  createPermissionDelegation, getMyPermissions, getPermissionCatalog, listPermissionDelegations,
  revokePermissionDelegation, revokePermissionOverride, setPermissionOverride, type PermissionDelegation, type PermissionItem,
} from './permissions.service'
import './PermissionsPage.css'

const labels: Record<string, string> = {
  'hr.directory.read': 'Consulter l’annuaire RH', 'hr.profile.write': 'Modifier les dossiers RH',
  'hr.contract.read': 'Consulter les contrats', 'hr.contract.write': 'Créer les contrats',
  'hr.assignment.write': 'Gérer les affectations', 'hr.leave.review': 'Traiter les congés',
  'hr.invitation.manage': 'Gérer les invitations', 'hr.self.read': 'Consulter son dossier',
  'hr.leave.request': 'Demander un congé', 'permissions.manage': 'Administrer les habilitations',
  'permissions.delegate': 'Déléguer une permission', 'direction.dashboard.read': 'Consulter les indicateurs de direction',
  'finance.analytics.read': 'Consulter les analyses financières', 'finance.reconciliation.read': 'Consulter les rapprochements',
  'finance.reconciliation.import': 'Importer les relevés financiers',
  'secretariat.queue.read': 'Consulter la file du secrétariat', 'secretariat.workflow.manage': 'Gérer les circuits du secrétariat',
  'admission.policy.read': 'Consulter la politique d’admission', 'admission.policy.manage': 'Configurer les règles d’admission',
  'admission.application.create': 'Créer une candidature', 'admission.application.read': 'Consulter les candidatures',
  'admission.application.update': 'Mettre à jour les dossiers en cours',
  'admission.documents.upload': 'Ajouter une pièce de candidature', 'admission.documents.read': 'Consulter les pièces de candidature',
  'admission.documents.verify': 'Vérifier les pièces de candidature',
  'admission.complement.request': 'Demander un complément de dossier',
  'admission.application.submit': 'Soumettre un dossier',
  'admission.application.prepare_decision': 'Préparer un dossier pour décision',
  'admission.application.accept': 'Accepter une candidature', 'admission.application.refuse': 'Refuser une candidature',
  'admission.application.convert': 'Convertir une candidature en inscription',
  'admission.application.expire': 'Appliquer la politique d’expiration',
}

export default function PermissionsPage() {
  const user = useContext(CurrentUserContext)
  const isAdmin = user?.role === 'ADMIN'
  const [catalog, setCatalog] = useState<string[]>([])
  const [mine, setMine] = useState<PermissionItem[]>([])
  const [staff, setStaff] = useState<StaffMember[]>([])
  const [delegations, setDelegations] = useState<PermissionDelegation[]>([])
  const [targetUser, setTargetUser] = useState('')
  const [permissionKey, setPermissionKey] = useState('hr.directory.read')
  const [reason, setReason] = useState('')
  const [delegationDays, setDelegationDays] = useState(7)
  const [overrideDays, setOverrideDays] = useState(7)
  const [overrideEffect, setOverrideEffect] = useState<'ALLOW' | 'DENY'>('ALLOW')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)

  const refresh = useCallback(async () => {
    setError('')
    try {
      const [keys, effective, members, grants] = await Promise.all([
        getPermissionCatalog(), getMyPermissions(), listStaffDirectory({ limit: 100 }), listPermissionDelegations(),
      ])
      setCatalog(keys.map((item) => item.permission_key))
      setMine(effective)
      setStaff(members)
      setDelegations(grants)
      if (!targetUser && members[0]) setTargetUser(members[0].user_id)
    } catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Chargement des habilitations impossible.') }
  }, [targetUser])

  useEffect(() => { queueMicrotask(() => void refresh()) }, [refresh])

  async function submitDelegation(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(''); setMessage('')
    try {
      await createPermissionDelegation({ grantee_user_id: targetUser, permission_key: permissionKey, reason, expires_in_days: delegationDays })
      setMessage('Délégation créée. Elle expirera automatiquement à la date indiquée.')
      setReason(''); await refresh()
    } catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Création de la délégation impossible.') }
    finally { setBusy(false) }
  }

  async function submitOverride(event: FormEvent) {
    event.preventDefault(); if (!isAdmin) return
    setBusy(true); setError(''); setMessage('')
    try {
      await setPermissionOverride(targetUser, { permission_key: permissionKey, effect: overrideEffect, reason, expires_in_days: overrideDays })
      setMessage('Dérogation enregistrée et auditée.')
      setReason(''); await refresh()
    } catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Modification de la permission impossible.') }
    finally { setBusy(false) }
  }

  async function resetOverride() {
    if (!isAdmin || !targetUser) return
    setBusy(true); setError('')
    try { await revokePermissionOverride(targetUser, permissionKey); setMessage('La permission revient à la règle de rôle.'); await refresh() }
    catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Restauration impossible.') }
    finally { setBusy(false) }
  }

  async function revoke(id: string) {
    setBusy(true); setError('')
    try { await revokePermissionDelegation(id); setMessage('Délégation révoquée immédiatement.'); await refresh() }
    catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Révocation impossible.') }
    finally { setBusy(false) }
  }

  return <main className="permissions-page">
    <header><p className="permissions-page__eyebrow">Sécurité · Gouvernance des accès</p><h1>Habilitations avancées</h1>
      <p>Les rôles définissent les droits de base. Les dérogations et délégations ajoutent un contrôle précis, limité et traçable.</p></header>
    {error ? <p className="permissions-page__error" role="alert">{error}</p> : null}
    {message ? <p className="permissions-page__success" role="status">{message}</p> : null}
    <section className="permissions-page__panel">
      <h2>Mes permissions effectives</h2>
      <p className="permissions-page__hint">Les permissions effectives tiennent compte du rôle, des dérogations actives et des délégations valides.</p>
      <div className="permissions-page__grid">{mine.map((item) => <article key={item.permission_key}>
        <span>{labels[item.permission_key] || item.permission_key}</span>
        <strong className={item.allowed ? 'is-allowed' : 'is-denied'}>{item.allowed ? 'Autorisé' : 'Non autorisé'}</strong>
      </article>)}</div>
    </section>
    <section className="permissions-page__panel">
      <h2>Déléguer temporairement une permission</h2>
      <p className="permissions-page__hint">Une délégation dure au maximum 30 jours. Elle ne peut pas être transmise à un autre membre.</p>
      <form onSubmit={submitDelegation}>
        <label>Membre bénéficiaire<select required value={targetUser} onChange={(e) => setTargetUser(e.target.value)}>
          <option value="">Sélectionner un membre</option>{staff.filter((member) => member.user_id !== user?.id).map((member) =>
            <option key={member.user_id} value={member.user_id}>{member.email} · {member.role}</option>)}
        </select></label>
        <label>Permission<select value={permissionKey} onChange={(e) => setPermissionKey(e.target.value)}>
          {catalog.filter((key) => !['permissions.manage', 'permissions.delegate'].includes(key)).map((key) =>
            <option key={key} value={key}>{labels[key] || key}</option>)}
        </select></label>
        <div className="permissions-page__row"><label>Durée (jours)<input type="number" min={1} max={30} value={delegationDays} onChange={(e) => setDelegationDays(Math.max(1, Math.min(30, Number(e.target.value))))} /></label>
          <label>Justification<input required minLength={5} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} /></label></div>
        <button disabled={busy || !targetUser}>Créer la délégation</button>
      </form>
    </section>
    {isAdmin ? <section className="permissions-page__panel">
      <h2>Dérogation d’accès par membre</h2>
      <p className="permissions-page__hint">Réservé à l’administrateur. Chaque modification est justifiée et inscrite dans l’audit.</p>
      <form onSubmit={submitOverride}>
        <label>Membre<select required value={targetUser} onChange={(e) => setTargetUser(e.target.value)}>
          <option value="">Sélectionner un membre</option>{staff.map((member) => <option key={member.user_id} value={member.user_id}>{member.email} · {member.role}</option>)}
        </select></label>
        <label>Permission<select value={permissionKey} onChange={(e) => setPermissionKey(e.target.value)}>
          {catalog.filter((key) => !['permissions.manage', 'permissions.delegate'].includes(key)).map((key) =>
            <option key={key} value={key}>{labels[key] || key}</option>)}
        </select></label>
        <div className="permissions-page__row"><label>Effet<select value={overrideEffect} onChange={(e) => setOverrideEffect(e.target.value as 'ALLOW' | 'DENY')}>
          <option value="ALLOW">Autoriser</option><option value="DENY">Refuser explicitement</option></select></label>
          <label>Expiration (jours)<input type="number" min={1} max={365} value={overrideDays} onChange={(e) => setOverrideDays(Math.max(1, Math.min(365, Number(e.target.value))))} /></label></div>
        <label>Justification<input required minLength={5} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} /></label>
        <div className="permissions-page__buttons"><button disabled={busy || !targetUser}>Enregistrer la dérogation</button>
          <button type="button" className="permissions-page__secondary" disabled={busy || !targetUser} onClick={() => void resetOverride()}>Restaurer le droit de base</button></div>
      </form>
    </section> : null}
    <section className="permissions-page__panel">
      <h2>Historique des délégations</h2>
      {delegations.length ? <div className="permissions-page__delegations">{delegations.map((item) => <article key={item.id}>
        <div><strong>{labels[item.permission_key] || item.permission_key}</strong><span>De {staff.find((member) => member.user_id === item.grantor_user_id)?.email || item.grantor_user_id.slice(0, 8)} à {staff.find((member) => member.user_id === item.grantee_user_id)?.email || item.grantee_user_id.slice(0, 8)}</span>
          <small>{item.reason} · expire le {new Date(item.expires_at).toLocaleDateString()}</small></div>
        {item.revoked_at ? <span>Révoquée</span> : (isAdmin || item.grantor_user_id === user?.id) ? <button type="button" disabled={busy} onClick={() => void revoke(item.id)}>Révoquer</button> : <span>Active</span>}
      </article>)}</div> : <p>Aucune délégation enregistrée.</p>}
    </section>
  </main>
}


