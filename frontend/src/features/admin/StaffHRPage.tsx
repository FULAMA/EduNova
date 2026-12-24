import { useCallback, useContext, useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'

import { ApiError } from '../../shared/api/client'
import { CurrentUserContext } from '../auth/components/current-user.context'
import { listStaffDirectory, type StaffMember } from './staff.service'
import ContextualHelp from '../guide/ContextualHelp'
import {
  createHRAssignment, createHRContract, createHRInvitation, decideHRLeave,
  listHRInvitations, listHRLeaves, listHRProfiles, listHRContracts, listHRAssignments,
  revokeHRInvitation, saveHRProfile,
  type HRInvitation, type HRLeave, type HRProfile, type HRContract, type HRAssignment,
} from './staff-hr.service'
import './StaffHRPage.css'

export default function StaffHRPage() {
  const user = useContext(CurrentUserContext)
  const [directory, setDirectory] = useState<StaffMember[]>([])
  const [profiles, setProfiles] = useState<HRProfile[]>([])
  const [invitations, setInvitations] = useState<HRInvitation[]>([])
  const [leaves, setLeaves] = useState<HRLeave[]>([])
  const [contracts, setContracts] = useState<HRContract[]>([])
  const [assignments, setAssignments] = useState<HRAssignment[]>([])
  const [selectedUser, setSelectedUser] = useState('')
  const [selectedProfile, setSelectedProfile] = useState('')
  const [inviteEmail, setInviteEmail] = useState('')
  const [inviteRole, setInviteRole] = useState('PROF')
  const [inviteToken, setInviteToken] = useState('')
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [position, setPosition] = useState('')
  const [department, setDepartment] = useState('')
  const [staffCode, setStaffCode] = useState('')
  const [phone, setPhone] = useState('')
  const [hireDate, setHireDate] = useState('')
  const [contractType, setContractType] = useState('FIXED_TERM')
  const [contractStart, setContractStart] = useState('')
  const [contractEnd, setContractEnd] = useState('')
  const [assignmentLabel, setAssignmentLabel] = useState('')
  const [assignmentType, setAssignmentType] = useState('DEPARTMENT')
  const [assignmentStart, setAssignmentStart] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const loadedSelection = useRef('')

  function applyProfileToForm(profile: HRProfile | undefined) {
    setFirstName(profile?.first_name ?? '')
    setLastName(profile?.last_name ?? '')
    setPosition(profile?.position ?? '')
    setDepartment(profile?.department ?? '')
    setStaffCode(profile?.staff_code ?? '')
    setPhone(profile?.professional_phone ?? '')
    setHireDate(profile?.hire_date ?? '')
  }

  const refresh = useCallback(async () => {
    setError('')
    try {
      const [staffRows, profileRows, invitationRows, leaveRows] = await Promise.all([
        listStaffDirectory({ limit: 100 }), listHRProfiles(), listHRInvitations(), listHRLeaves(),
      ])
      setDirectory(staffRows)
      setProfiles(profileRows)
      setInvitations(invitationRows)
      setLeaves(leaveRows)
      const effectiveUserId = selectedUser || staffRows[0]?.user_id || ''
      if (effectiveUserId) loadedSelection.current = effectiveUserId
      const profileForSelection = profileRows.find((profile) => profile.user_id === effectiveUserId)
      applyProfileToForm(profileForSelection)
      const activeProfileId = profileForSelection?.id ?? ''
      if (!selectedUser && effectiveUserId) setSelectedUser(effectiveUserId)
      setSelectedProfile(activeProfileId)
      if (activeProfileId) {
        const [contractRows, assignmentRows] = await Promise.all([
          listHRContracts(activeProfileId), listHRAssignments(activeProfileId),
        ])
        setContracts(contractRows)
        setAssignments(assignmentRows)
      } else {
        setContracts([])
        setAssignments([])
      }
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Chargement RH impossible.')
    } finally {
      setLoading(false)
    }
  }, [selectedUser])

  useEffect(() => {
    if (selectedUser && selectedUser === loadedSelection.current) return
    loadedSelection.current = selectedUser
    queueMicrotask(() => void refresh())
  }, [refresh, selectedUser])

  async function submitProfile(event: FormEvent) {
    event.preventDefault()
    if (!selectedUser) return
    setBusy(true); setError(''); setMessage('')
    try {
      const saved = await saveHRProfile(selectedUser, {
        first_name: firstName, last_name: lastName, position, department: department || null,
        staff_code: staffCode || null, professional_phone: phone || null, hire_date: hireDate || null, employment_status: 'ACTIVE',
      })
      setSelectedProfile(saved.id)
      setMessage('Dossier professionnel enregistré.')
      await refresh()
    } catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Enregistrement impossible.') }
    finally { setBusy(false) }
  }

  async function submitInvitation(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(''); setMessage(''); setInviteToken('')
    try {
      const created = await createHRInvitation({ email: inviteEmail, role: inviteRole, expires_in_hours: 72 })
      setInviteToken(created.token)
      setMessage('Invitation créée. Copiez le jeton affiché une seule fois et transmettez-le au destinataire par un canal sûr.')
      setInviteEmail('')
      await refresh()
    } catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Création de l’invitation impossible.') }
    finally { setBusy(false) }
  }

  async function submitContract(event: FormEvent) {
    event.preventDefault(); if (!selectedProfile) return
    setBusy(true); setError(''); setMessage('')
    try {
      await createHRContract(selectedProfile, { contract_type: contractType, start_date: contractStart, end_date: contractEnd || null, status: 'DRAFT' })
      setMessage('Contrat enregistré en brouillon.'); await refresh()
    } catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Création du contrat impossible.') }
    finally { setBusy(false) }
  }

  async function submitAssignment(event: FormEvent) {
    event.preventDefault(); if (!selectedProfile) return
    setBusy(true); setError(''); setMessage('')
    try {
      await createHRAssignment(selectedProfile, { assignment_type: assignmentType, label: assignmentLabel, start_date: assignmentStart, status: 'ACTIVE' })
      setMessage('Affectation enregistrée.'); setAssignmentLabel(''); await refresh()
    } catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Création de l’affectation impossible.') }
    finally { setBusy(false) }
  }

  async function decideLeave(leaveId: string, decision: 'APPROVED' | 'REJECTED') {
    const reason = decision === 'REJECTED' ? window.prompt('Motif obligatoire du refus :') : undefined
    if (decision === 'REJECTED' && !reason?.trim()) return
    setBusy(true); setError('')
    try { await decideHRLeave(leaveId, decision, reason ?? undefined); setMessage('Demande traitée.'); await refresh() }
    catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Traitement impossible.') }
    finally { setBusy(false) }
  }

  return (
    <main className="staff-hr">
      <header className="staff-hr__header">
        <div><p className="staff-hr__eyebrow">Administration · Ressources humaines</p><h1>Gestion des ressources humaines</h1>
          <p>Centralisez les dossiers, les contrats, les affectations, les congés et les accès du personnel.</p></div>
        <button type="button" onClick={() => { setLoading(true); void refresh() }} disabled={busy || loading}>Actualiser</button>
      </header>
      <ContextualHelp
        title="Comprendre le cycle de gestion du personnel"
        summary="Le dossier RH centralise les informations professionnelles d’un compte déjà rattaché à cet établissement. Les opérations restent limitées aux membres du tenant courant et aux permissions du gestionnaire."
        steps={[
          'Invitez d’abord le collaborateur avec son adresse professionnelle et le rôle strictement nécessaire.',
          'Transmettez le jeton d’invitation par un canal sûr : il est affiché une seule fois et ne remplace pas la vérification de l’identité.',
          'Créez ou complétez le dossier professionnel après avoir vérifié le compte et les informations d’identité.',
          'Enregistrez les contrats en brouillon pour contrôle avant toute validation officielle.',
          'Documentez les affectations avec leur date d’effet et traitez les congés avec une décision traçable.'
        ]}
        warning="Une invitation n’est pas un contrat de travail. Ne choisissez pas un rôle supérieur au besoin réel et ne partagez jamais le jeton dans un espace public."
      />
      {error ? <p className="staff-hr__alert" role="alert">{error}</p> : null}
      {message ? <p className="staff-hr__notice" role="status">{message}</p> : null}
      <section className="staff-hr__metrics">
        <article><span>Dossiers RH</span><strong>{profiles.length}</strong></article>
        <article><span>Invitations en attente</span><strong>{invitations.filter((item) => item.status === 'PENDING').length}</strong></article>
        <article><span>Congés à traiter</span><strong>{leaves.filter((item) => item.status === 'PENDING').length}</strong></article>
      </section>

      <section className="staff-hr__grid">
        <article className="staff-hr__panel">
          <h2>Créer une invitation sécurisée</h2>
          <p className="staff-hr__help-text">Utilisez l’adresse professionnelle nominative du collaborateur. Le rôle attribué détermine les fonctionnalités accessibles dans cet établissement.</p>
          <form onSubmit={submitInvitation}>
            <label>E-mail professionnel<input type="email" required value={inviteEmail} onChange={(e) => setInviteEmail(e.target.value)} /></label>
            <label>Rôle<select value={inviteRole} onChange={(e) => setInviteRole(e.target.value)}>
              <option value="PROF">Enseignant</option>
              {user?.role === 'ADMIN' ? <><option value="ACCOUNTANT">Comptable</option><option value="CASHIER">Caissier</option>
                <option value="SECRETARIAT">Secrétariat</option><option value="DIRECTION">Direction</option><option value="ADMIN">Administrateur</option></> : null}
            </select></label>
            <button disabled={busy}>Créer l’invitation</button>
          </form>
          {inviteToken ? <div className="staff-hr__token"><strong>Jeton affiché une seule fois</strong><code>{inviteToken}</code>
            <button type="button" onClick={() => void navigator.clipboard?.writeText(inviteToken)}>Copier le jeton</button></div> : null}
          <ul className="staff-hr__compact-list">{invitations.slice(0, 8).map((item) => <li key={item.id}>
            <span><strong>{item.email}</strong><small>{item.role} · {item.status} · expire {new Date(item.expires_at).toLocaleDateString()}</small></span>
            {item.status === 'PENDING' ? <button type="button" className="staff-hr__text-button" onClick={() => void revokeHRInvitation(item.id).then(refresh).catch(() => setError('Révocation impossible.'))}>Révoquer</button> : null}
          </li>)}</ul>
        </article>

        <article className="staff-hr__panel">
          <h2>Dossier professionnel</h2>
          <p className="staff-hr__help-text">Sélectionnez un compte membre de cet établissement. Le matricule doit être unique selon les règles internes de l’école ; utilisez une date d’embauche vérifiée.</p>
          {loading ? <p role="status">Chargement des dossiers du personnel…</p> : null}
          <form onSubmit={submitProfile}>
            <label>Compte rattaché<select required value={selectedUser} onChange={(e) => {
              const userId = e.target.value
              const profile = profiles.find((item) => item.user_id === userId)
              setSelectedUser(userId)
              setSelectedProfile(profile?.id ?? '')
              setContracts([])
              setAssignments([])
              applyProfileToForm(profile)
            }}>
              <option value="">Sélectionner un membre</option>{directory.map((item) => <option key={item.user_id} value={item.user_id}>{item.email} · {item.role}</option>)}
            </select></label>
            <div className="staff-hr__two-col">
              <label>Prénom<input required value={firstName} onChange={(e) => setFirstName(e.target.value)} /></label>
              <label>Nom<input required value={lastName} onChange={(e) => setLastName(e.target.value)} /></label>
            </div>
            <label>Fonction<input required value={position} onChange={(e) => setPosition(e.target.value)} placeholder="Ex. Enseignant de mathématiques" /></label>
            <div className="staff-hr__two-col">
              <label>Département<input value={department} onChange={(e) => setDepartment(e.target.value)} /></label>
              <label>Matricule<input value={staffCode} onChange={(e) => setStaffCode(e.target.value)} /></label>
            </div>
            <div className="staff-hr__two-col">
              <label>Téléphone professionnel<input value={phone} onChange={(e) => setPhone(e.target.value)} /></label>
              <label>Date d’embauche<input type="date" value={hireDate} onChange={(e) => setHireDate(e.target.value)} /></label>
            </div>
            <button disabled={busy || loading || !selectedUser}>Enregistrer le dossier</button>
          </form>
        </article>

        <article className="staff-hr__panel">
          <h2>Contrat professionnel</h2>
          <p className="staff-hr__help-text">Le contrat est créé en brouillon : vérifiez le type, la période et les pièces justificatives avant validation selon la procédure de l’établissement.</p>
          <form onSubmit={submitContract}>
            <label>Dossier RH<select required value={selectedProfile} onChange={(e) => setSelectedProfile(e.target.value)}>
              <option value="">Sélectionner</option>{profiles.map((p) => <option key={p.id} value={p.id}>{p.first_name} {p.last_name} · {p.staff_code || p.email}</option>)}
            </select></label>
            <label>Type de contrat<select value={contractType} onChange={(e) => setContractType(e.target.value)}>
              <option value="PERMANENT">CDI</option><option value="FIXED_TERM">CDD</option><option value="PROBATION">Période d’essai</option><option value="CONSULTANCY">Consultance</option><option value="INTERNSHIP">Stage</option><option value="VOLUNTEER">Bénévolat</option>
            </select></label>
            <div className="staff-hr__two-col"><label>Début<input type="date" required value={contractStart} onChange={(e) => setContractStart(e.target.value)} /></label>
              <label>Fin<input type="date" value={contractEnd} onChange={(e) => setContractEnd(e.target.value)} /></label></div>
            <button disabled={busy || !selectedProfile}>Créer en brouillon</button>
          </form>
          <ul className="staff-hr__compact-list">{contracts.map((contract) => <li key={contract.id}>
            <span><strong>{contract.contract_type} · {contract.reference || 'Sans référence'}</strong>
              <small>{contract.start_date} — {contract.end_date || 'Sans échéance'} · {contract.status}</small></span>
          </li>)}</ul>
        </article>

        <article className="staff-hr__panel">
          <h2>Affectation interne</h2>
          <p className="staff-hr__help-text">Exemples : « Département des sciences », « Titulaire 3e secondaire A » ou « Responsable de laboratoire ». La date d’effet permet de suivre l’historique des responsabilités.</p>
          <form onSubmit={submitAssignment}>
            <label>Dossier RH<select required value={selectedProfile} onChange={(e) => setSelectedProfile(e.target.value)}>
              <option value="">Sélectionner</option>{profiles.map((p) => <option key={p.id} value={p.id}>{p.first_name} {p.last_name}</option>)}
            </select></label>
            <label>Type<select value={assignmentType} onChange={(e) => setAssignmentType(e.target.value)}>
              <option value="DEPARTMENT">Département</option><option value="POSITION">Fonction</option><option value="CLASS">Classe</option><option value="SUBJECT">Matière</option><option value="DUTY">Mission</option>
            </select></label>
            <label>Libellé<input required value={assignmentLabel} onChange={(e) => setAssignmentLabel(e.target.value)} /></label>
            <label>Date d’effet<input type="date" required value={assignmentStart} onChange={(e) => setAssignmentStart(e.target.value)} /></label>
            <button disabled={busy || !selectedProfile}>Affecter</button>
          </form>
          <ul className="staff-hr__compact-list">{assignments.map((assignment) => <li key={assignment.id}>
            <span><strong>{assignment.label}</strong>
              <small>{assignment.assignment_type} · {assignment.start_date} — {assignment.end_date || 'En cours'} · {assignment.status}</small></span>
          </li>)}</ul>
        </article>
      </section>

      <section className="staff-hr__panel staff-hr__leave">
        <h2>Demandes de congé et d’absence</h2>
        <p className="staff-hr__help-text">Contrôlez la période, le type de congé et le motif avant décision. Un refus exige un motif explicite ; une approbation doit respecter les règles internes et le solde applicable.</p>
        {leaves.length === 0 ? <p>Aucune demande enregistrée.</p> : <div className="staff-hr__table-wrap"><table>
          <thead><tr><th>Type</th><th>Période</th><th>Motif</th><th>Statut</th><th>Décision</th></tr></thead>
          <tbody>{leaves.map((leave) => <tr key={leave.id}><td>{leave.leave_type}</td><td>{leave.start_date} — {leave.end_date}</td>
            <td>{leave.reason || '—'}</td><td>{leave.status}</td><td>{leave.status === 'PENDING' ? <span className="staff-hr__actions">
              <button type="button" disabled={busy} onClick={() => void decideLeave(leave.id, 'APPROVED')}>Approuver</button>
              <button type="button" className="staff-hr__danger" disabled={busy} onClick={() => void decideLeave(leave.id, 'REJECTED')}>Refuser</button>
            </span> : leave.decision_reason || '—'}</td></tr>)}</tbody>
        </table></div>}
      </section>
      <p className="staff-hr__footnote">Les rémunérations, données médicales et pièces contractuelles sensibles ne sont pas exposées dans ce premier écran. Les invitations ne sont pas envoyées par e-mail automatiquement.</p>
    </main>
  )
}



