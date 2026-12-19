import { useCallback, useEffect, useState } from 'react'
import { ApiError, apiRequest } from '../../shared/api/client'
import './PlatformControlPage.css'

type Overview = { tenants_total: number; tenants_active: number; subscriptions: Record<string, number>; open_incidents: Record<string, number>; upcoming_maintenance: number }
type Tenant = { tenant_uid: string; name: string; plan_code: string | null; subscription_status: string | null; subscription_id: string | null }
type Plan = { id: string; code: string; name: string; amount_minor: number; currency: string; billing_interval: string; trial_days: number }
type Incident = { id: string; title: string; severity: string; status: string; occurrence_count: number }
type Maintenance = { id: string; title: string; starts_at: string; ends_at: string; status: string }

const emptyPlan = { code: '', name: '', amount_minor: '0', currency: 'USD', billing_interval: 'MONTHLY', trial_days: '14' }
const emptyMaintenance = { title: '', description: '', starts_at: '', ends_at: '' }

export default function PlatformControlPage() {
  const [overview, setOverview] = useState<Overview | null>(null)
  const [tenants, setTenants] = useState<Tenant[]>([])
  const [plans, setPlans] = useState<Plan[]>([])
  const [incidents, setIncidents] = useState<Incident[]>([])
  const [maintenance, setMaintenance] = useState<Maintenance[]>([])
  const [planDraft, setPlanDraft] = useState(emptyPlan)
  const [subscriptionDraft, setSubscriptionDraft] = useState({ tenant_id: '', plan_id: '', status: 'TRIAL' })
  const [maintenanceDraft, setMaintenanceDraft] = useState(emptyMaintenance)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)

  const refresh = useCallback(async () => {
    setError('')
    try {
      const [metrics, tenantPage, planPage, incidentPage, maintenancePage] = await Promise.all([
        apiRequest<Overview>('/platform-control/overview'),
        apiRequest<{ items: Tenant[] }>('/platform-control/tenants'),
        apiRequest<{ items: Plan[] }>('/platform-control/plans'),
        apiRequest<{ items: Incident[] }>('/platform-control/incidents'),
        apiRequest<{ items: Maintenance[] }>('/platform-control/maintenance'),
      ])
      setOverview(metrics); setTenants(tenantPage.items); setPlans(planPage.items)
      setIncidents(incidentPage.items); setMaintenance(maintenancePage.items)
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'Console plateforme indisponible.')
    }
  }, [])

  useEffect(() => { void refresh() }, [refresh])

  async function runAction(action: () => Promise<unknown>, success: string) {
    setBusy(true); setError(''); setMessage('')
    try { await action(); setMessage(success); await refresh() }
    catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Opération impossible.') }
    finally { setBusy(false) }
  }

  async function createPlan(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    await runAction(async () => {
      await apiRequest('/platform-control/plans', { method: 'POST', body: JSON.stringify({
        ...planDraft, amount_minor: Number(planDraft.amount_minor), trial_days: Number(planDraft.trial_days), description: '',
      }) })
      setPlanDraft(emptyPlan)
    }, 'Formule commerciale créée.')
  }

  async function assignSubscription(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    await runAction(async () => {
      await apiRequest('/platform-control/subscriptions', { method: 'POST', body: JSON.stringify({
        ...subscriptionDraft, starts_at: new Date().toISOString(),
      }) })
      setSubscriptionDraft({ tenant_id: '', plan_id: '', status: 'TRIAL' })
    }, 'Abonnement attribué.')
  }

  async function changeSubscription(tenant: Tenant, status: 'ACTIVE' | 'SUSPENDED') {
    if (!tenant.subscription_id) return
    const reason = window.prompt('Motif obligatoire pour cette transition :')
    if (!reason || reason.trim().length < 3) return
    await runAction(async () => {
      await apiRequest('/platform-control/subscriptions/' + tenant.subscription_id + '/status', {
        method: 'POST', body: JSON.stringify({ status, reason: reason.trim() }),
      })
    }, 'Abonnement mis à jour : ' + status + '.')
  }

  async function createMaintenance(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    await runAction(async () => {
      await apiRequest('/platform-control/maintenance', { method: 'POST', body: JSON.stringify({
        ...maintenanceDraft, starts_at: new Date(maintenanceDraft.starts_at).toISOString(),
        ends_at: new Date(maintenanceDraft.ends_at).toISOString(),
      }) })
      setMaintenanceDraft(emptyMaintenance)
    }, 'Fenêtre de maintenance planifiée.')
  }

  async function resolveIncident(id: string) {
    await runAction(async () => {
      await apiRequest('/platform-control/incidents/' + id + '/resolve', { method: 'POST' })
    }, 'Incident résolu.')
  }

  const openCount = Object.values(overview?.open_incidents ?? {}).reduce((total, count) => total + count, 0)
  return (
    <main className="platform-control">
      <header className="platform-control__header">
        <div><p className="platform-control__eyebrow">ESPACE ÉDITEUR · ACCÈS PRIVILÉGIÉ</p><h1>EduNova Control Center</h1><p>Administration SaaS, abonnements et opérations.</p></div>
        <button type="button" disabled={busy} onClick={() => void refresh()}>Actualiser</button>
      </header>
      {error ? <p className="platform-control__alert" role="alert">{error}</p> : null}
      {message ? <p className="platform-control__success" role="status">{message}</p> : null}
      <section className="platform-control__metrics">
        <article><span>Établissements</span><strong>{overview?.tenants_total ?? '—'}</strong><small>{overview?.tenants_active ?? '—'} actifs</small></article>
        <article><span>Abonnements actifs</span><strong>{overview?.subscriptions?.ACTIVE ?? 0}</strong><small>{overview?.subscriptions?.TRIAL ?? 0} en essai</small></article>
        <article><span>Incidents ouverts</span><strong>{openCount}</strong><small>{overview?.open_incidents?.CRITICAL ?? 0} critiques</small></article>
        <article><span>Maintenances à venir</span><strong>{overview?.upcoming_maintenance ?? '—'}</strong><small>fenêtres planifiées</small></article>
      </section>
      <section className="platform-control__grid">
        <article className="platform-control__panel"><h2>Établissements et abonnements</h2>
          <div className="platform-control__table-wrap"><table><thead><tr><th>Établissement</th><th>UID tenant</th><th>Formule</th><th>Statut</th><th>Action</th></tr></thead><tbody>
            {tenants.map((tenant) => <tr key={tenant.tenant_uid}><td>{tenant.name}</td><td><code>{tenant.tenant_uid}</code></td><td>{tenant.plan_code ?? 'Non attribuée'}</td><td>{tenant.subscription_status ?? 'Sans abonnement'}</td><td>
              {tenant.subscription_id && tenant.subscription_status === 'ACTIVE' ? <button className="platform-control__button-muted" disabled={busy} onClick={() => void changeSubscription(tenant, 'SUSPENDED')}>Suspendre</button> : null}
              {tenant.subscription_id && tenant.subscription_status === 'SUSPENDED' ? <button disabled={busy} onClick={() => void changeSubscription(tenant, 'ACTIVE')}>Réactiver</button> : null}
            </td></tr>)}
            {!tenants.length ? <tr><td colSpan={5}>Aucun établissement.</td></tr> : null}
          </tbody></table></div>
        </article>
        <article className="platform-control__panel"><h2>Incidents et erreurs</h2>
          {incidents.map((incident) => <div className="platform-control__incident" key={incident.id}>
            <div><strong>{incident.title}</strong><small>{incident.severity} · {incident.occurrence_count} occurrence(s)</small></div>
            {incident.status !== 'RESOLVED' ? <button disabled={busy} type="button" onClick={() => void resolveIncident(incident.id)}>Résoudre</button> : <span>Résolu</span>}
          </div>)}
          {!incidents.length ? <p>Aucun incident enregistré.</p> : null}
        </article>
      </section>
      <section className="platform-control__grid">
        <article className="platform-control__panel"><h2>Créer une formule commerciale</h2>
          <form onSubmit={(event) => void createPlan(event)}>
            <label>Code<input required pattern="[A-Z0-9_-]+" value={planDraft.code} onChange={(event) => setPlanDraft({ ...planDraft, code: event.target.value.toUpperCase() })} /></label>
            <label>Nom<input required value={planDraft.name} onChange={(event) => setPlanDraft({ ...planDraft, name: event.target.value })} /></label>
            <div className="platform-control__form-row">
              <label>Prix (unités mineures)<input type="number" min="0" value={planDraft.amount_minor} onChange={(event) => setPlanDraft({ ...planDraft, amount_minor: event.target.value })} /></label>
              <label>Devise<select value={planDraft.currency} onChange={(event) => setPlanDraft({ ...planDraft, currency: event.target.value })}><option>USD</option><option>CDF</option><option>EUR</option></select></label>
            </div>
            <div className="platform-control__form-row">
              <label>Périodicité<select value={planDraft.billing_interval} onChange={(event) => setPlanDraft({ ...planDraft, billing_interval: event.target.value })}><option value="MONTHLY">Mensuelle</option><option value="YEARLY">Annuelle</option><option value="LIFETIME">Unique</option></select></label>
              <label>Essai (jours)<input type="number" min="0" max="365" value={planDraft.trial_days} onChange={(event) => setPlanDraft({ ...planDraft, trial_days: event.target.value })} /></label>
            </div>
            <button disabled={busy} type="submit">Créer la formule</button>
          </form>
        </article>
        <article className="platform-control__panel"><h2>Attribuer un abonnement</h2>
          <form onSubmit={(event) => void assignSubscription(event)}>
            <label>Établissement<select required value={subscriptionDraft.tenant_id} onChange={(event) => setSubscriptionDraft({ ...subscriptionDraft, tenant_id: event.target.value })}><option value="">Sélectionner une école</option>{tenants.filter((tenant) => !tenant.subscription_id).map((tenant) => <option key={tenant.tenant_uid} value={tenant.tenant_uid}>{tenant.name}</option>)}</select></label>
            <label>Formule<select required value={subscriptionDraft.plan_id} onChange={(event) => setSubscriptionDraft({ ...subscriptionDraft, plan_id: event.target.value })}><option value="">Sélectionner une formule</option>{plans.map((plan) => <option key={plan.id} value={plan.id}>{plan.name} ({plan.code})</option>)}</select></label>
            <label>Statut initial<select value={subscriptionDraft.status} onChange={(event) => setSubscriptionDraft({ ...subscriptionDraft, status: event.target.value })}><option value="TRIAL">Essai</option><option value="ACTIVE">Actif</option></select></label>
            <button disabled={busy || !plans.length || !tenants.some((tenant) => !tenant.subscription_id)} type="submit">Attribuer</button>
          </form>
        </article>
      </section>
      <section className="platform-control__grid">
        <article className="platform-control__panel"><h2>Planifier une maintenance</h2>
          <form onSubmit={(event) => void createMaintenance(event)}>
            <label>Titre<input required minLength={3} value={maintenanceDraft.title} onChange={(event) => setMaintenanceDraft({ ...maintenanceDraft, title: event.target.value })} /></label>
            <label>Description<textarea rows={3} value={maintenanceDraft.description} onChange={(event) => setMaintenanceDraft({ ...maintenanceDraft, description: event.target.value })} /></label>
            <div className="platform-control__form-row">
              <label>Début<input required type="datetime-local" value={maintenanceDraft.starts_at} onChange={(event) => setMaintenanceDraft({ ...maintenanceDraft, starts_at: event.target.value })} /></label>
              <label>Fin<input required type="datetime-local" value={maintenanceDraft.ends_at} onChange={(event) => setMaintenanceDraft({ ...maintenanceDraft, ends_at: event.target.value })} /></label>
            </div>
            <button disabled={busy} type="submit">Planifier</button>
          </form>
          <h3>Maintenances enregistrées</h3>
          {maintenance.slice(0, 5).map((item) => <div className="platform-control__incident" key={item.id}><div><strong>{item.title}</strong><small>{new Date(item.starts_at).toLocaleString()} · {item.status}</small></div></div>)}
          {!maintenance.length ? <p>Aucune maintenance planifiée.</p> : null}
        </article>
        <article className="platform-control__panel"><h2>Catalogue des formules</h2>
          {plans.map((plan) => <div className="platform-control__incident" key={plan.id}><div><strong>{plan.name} · {plan.code}</strong><small>{(plan.amount_minor / 100).toFixed(2)} {plan.currency} · {plan.billing_interval} · essai {plan.trial_days} j</small></div></div>)}
          {!plans.length ? <p>Aucune formule créée.</p> : null}
        </article>
      </section>
      <p className="platform-control__footnote">Les changements de statut exigent un motif et sont audités. Les encaissements récurrents, factures et notifications restent à intégrer à un prestataire de paiement.</p>
    </main>
  )
}
