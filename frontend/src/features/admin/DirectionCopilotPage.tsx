import { useCallback, useEffect, useState } from 'react'

import { ApiError } from '../../shared/api/client'
import { getDirectionCopilotSummary, type DirectionCopilotData } from './direction-copilot.service'
import './DirectionCopilotPage.css'

function money(value: string, currency: string) {
  const numeric = Number(value)
  return Number.isFinite(numeric) ? new Intl.NumberFormat('fr-FR', { style: 'currency', currency, maximumFractionDigits: 2 }).format(numeric) : value
}

export default function DirectionCopilotPage() {
  const [data, setData] = useState<DirectionCopilotData | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const refresh = useCallback(async () => {
    setBusy(true); setError('')
    try { setData(await getDirectionCopilotSummary()) }
    catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Analyse de direction indisponible.') }
    finally { setBusy(false) }
  }, [])

  useEffect(() => { queueMicrotask(() => void refresh()) }, [refresh])

  if (!data && busy) return <main className="direction-copilot"><p>Calcul des indicateurs de l’établissement…</p></main>
  if (!data && error) return <main className="direction-copilot"><p className="direction-copilot__error">{error}</p><button onClick={() => void refresh()}>Réessayer</button></main>
  if (!data) return null

  const m = data.metrics
  const cards = [
    ['Élèves actifs', m.active_students],
    ['Inscriptions actives', m.active_enrollments],
    ['Nouvelles inscriptions · 30 jours', m.enrollments_last_30_days],
    ['Dossiers RH actifs', m.staff_profiles_active],
    ['Congés à traiter', m.pending_leave_requests],
    ['Dossiers secrétariat en attente', m.pending_document_requests],
    ['Invitations à envoyer / finaliser', m.pending_invitations],
    ['Invitations expirées', m.expired_pending_invitations],
  ] as const
  const currencies = Object.keys(m.financial.expected)

  return <main className="direction-copilot">
    <header className="direction-copilot__header">
      <div><p className="direction-copilot__eyebrow">Direction · Intelligence opérationnelle</p><h1>Copilote IA de direction</h1>
        <p>{data.summary}</p></div>
      <div className="direction-copilot__header-actions">
        <span className={data.analysis_mode === 'AI_AGGREGATE' ? 'direction-copilot__mode direction-copilot__mode--ai' : 'direction-copilot__mode'}>
          {data.analysis_mode === 'AI_AGGREGATE' ? 'Analyse IA agrégée' : 'Analyse locale'}
        </span>
        <button type="button" disabled={busy} onClick={() => void refresh()}>Actualiser</button>
      </div>
    </header>
    {error ? <p className="direction-copilot__error" role="alert">{error}</p> : null}
    <section className="direction-copilot__metrics">{cards.map(([label, value]) =>
      <article key={label}><span>{label}</span><strong>{value}</strong></article>)}</section>
    <section className="direction-copilot__panel">
      <h2>Situation financière</h2>
      {currencies.length ? <div className="direction-copilot__financial">{currencies.map((currency) => <article key={currency}>
        <h3>{currency}</h3><dl><div><dt>Montant attendu</dt><dd>{money(m.financial.expected[currency], currency)}</dd></div>
          <div><dt>Encaissé</dt><dd>{money(m.financial.collected[currency] || '0', currency)}</dd></div>
          <div><dt>Solde restant</dt><dd>{money(m.financial.outstanding[currency] || '0', currency)}</dd></div>
          <div><dt>Taux de recouvrement</dt><dd>{m.financial.recovery_rate_percent[currency] == null ? '—' : `${m.financial.recovery_rate_percent[currency]} %`}</dd></div>
        </dl></article>)}</div> : <p>Aucune charge financière agrégée disponible.</p>}
      {Object.keys(m.overdue_charges_by_currency).length ? <div className="direction-copilot__overdue">
        <strong>Impayés échus</strong>{Object.entries(m.overdue_charges_by_currency).map(([currency, value]) =>
          <span key={currency}>{value.charge_count} frais · {money(value.outstanding, currency)} ({currency})</span>)}
      </div> : <p>Aucun impayé échu détecté dans les données disponibles.</p>}
    </section>
    <section className="direction-copilot__panel">
      <h2>Alertes opérationnelles</h2>
      {data.alerts.length ? <div className="direction-copilot__alerts">{data.alerts.map((alert) => <article key={alert.key}>
        <span className={`direction-copilot__severity direction-copilot__severity--${alert.severity.toLowerCase()}`}>{alert.severity}</span>
        <div><strong>{alert.title}</strong><p>{alert.description}</p><small>Indicateur : {alert.evidence_key}</small></div>
      </article>)}</div> : <p>Aucune alerte détectée sur les indicateurs surveillés.</p>}
    </section>
    <section className="direction-copilot__panel">
      <h2>Recommandations à examiner</h2>
      {data.recommendations.length ? <ul className="direction-copilot__recommendations">{data.recommendations.map((item, index) =>
        <li key={`${item.metric_key}-${index}`}><p>{item.action}</p><small>Preuve : {item.metric_key} · {JSON.stringify(item.evidence)} · {item.source}</small></li>)}</ul>
        : <p>Aucune recommandation supplémentaire.</p>}
    </section>
    <footer className="direction-copilot__footer">
      <strong>Contrôle humain obligatoire</strong>
      <p>Les indicateurs sont calculés depuis les données de l’établissement. L’IA ne reçoit que des agrégats si l’autorisation de traitement externe est activée. Elle ne peut ni modifier les dossiers, ni valider un paiement, ni décider d’une admission ou d’une sanction.</p>
      <small>Généré le {new Date(data.generated_at).toLocaleString('fr-FR')} · Portée : {data.data_scope}</small>
      {data.limitations.map((item) => <small key={item}>{item}</small>)}
    </footer>
  </main>
}
