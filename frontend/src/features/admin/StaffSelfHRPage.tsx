import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import { ApiError } from '../../shared/api/client'
import { getMyHRProfile, listMyHRLeaves, submitMyHRLeave, type MyHRProfile, type MyLeaveRequest } from './staff-self.service'
import './StaffSelfHRPage.css'

export default function StaffSelfHRPage() {
  const [profile, setProfile] = useState<MyHRProfile | null>(null)
  const [leaves, setLeaves] = useState<MyLeaveRequest[]>([])
  const [leaveType, setLeaveType] = useState('ANNUAL')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [reason, setReason] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)

  async function refresh() {
    setError('')
    try {
      const [ownProfile, ownLeaves] = await Promise.all([getMyHRProfile(), listMyHRLeaves()])
      setProfile(ownProfile); setLeaves(ownLeaves)
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Impossible de charger votre espace RH.')
    }
  }
  useEffect(() => { queueMicrotask(() => void refresh()) }, [])

  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(''); setMessage('')
    try {
      await submitMyHRLeave({ leave_type: leaveType, start_date: startDate, end_date: endDate, reason: reason || undefined })
      setMessage('Votre demande a été transmise à la direction.'); setReason(''); await refresh()
    } catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Envoi de la demande impossible.') }
    finally { setBusy(false) }
  }

  return <main className="staff-self-hr">
    <header><p className="staff-self-hr__eyebrow">Espace personnel</p><h1>Mes congés et absences</h1>
      <p>Soumettez une demande et suivez son traitement par votre établissement.</p></header>
    {error ? <p className="staff-self-hr__error" role="alert">{error}</p> : null}
    {message ? <p className="staff-self-hr__success" role="status">{message}</p> : null}
    {profile ? <section className="staff-self-hr__profile"><strong>{profile.first_name} {profile.last_name}</strong><span>{profile.position} · {profile.staff_code || 'Sans matricule'}</span></section>
      : <p className="staff-self-hr__hint">Votre dossier professionnel doit être créé par l’administration avant votre première demande.</p>}
    <section className="staff-self-hr__panel"><h2>Nouvelle demande</h2>
      <form onSubmit={submit}>
        <label>Type d’absence<select value={leaveType} onChange={(e) => setLeaveType(e.target.value)}>
          <option value="ANNUAL">Congé annuel</option><option value="SICK">Congé maladie</option><option value="MATERNITY">Maternité</option><option value="PATERNITY">Paternité</option><option value="FAMILY">Événement familial</option><option value="UNPAID">Congé sans solde</option><option value="OTHER">Autre</option>
        </select></label>
        <div className="staff-self-hr__dates"><label>Début<input type="date" required value={startDate} onChange={(e) => setStartDate(e.target.value)} /></label>
          <label>Fin<input type="date" required value={endDate} onChange={(e) => setEndDate(e.target.value)} /></label></div>
        <label>Commentaire (facultatif)<textarea maxLength={1000} value={reason} onChange={(e) => setReason(e.target.value)} /></label>
        <button disabled={busy || !profile}>Soumettre la demande</button>
      </form>
    </section>
    <section className="staff-self-hr__panel"><h2>Historique de mes demandes</h2>
      {leaves.length ? <div className="staff-self-hr__list">{leaves.map((leave) => <article key={leave.id}>
        <div><strong>{leave.leave_type}</strong><span>{leave.start_date} — {leave.end_date}</span></div>
        <span className={`staff-self-hr__status staff-self-hr__status--${leave.status.toLowerCase()}`}>{leave.status}</span>
        {leave.decision_reason ? <p>{leave.decision_reason}</p> : null}
      </article>)}</div> : <p>Aucune demande enregistrée.</p>}
    </section>
  </main>
}
