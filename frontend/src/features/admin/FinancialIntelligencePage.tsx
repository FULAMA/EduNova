import { useCallback, useEffect, useState } from 'react'

import { ApiError } from '../../shared/api/client'
import {
  getFinancialIntelligenceSummary, getReconciliationBatch, importFinancialStatement,
  listReconciliationBatches, type FinancialIntelligenceSummary, type FinancialStatementRow,
  type ReconciliationBatch,
} from './financial-intelligence.service'
import './FinancialIntelligencePage.css'

function parseCsvLine(line: string, delimiter: string): string[] {
  const values: string[] = []
  let value = ''; let quoted = false
  for (let i = 0; i < line.length; i += 1) {
    const char = line[i]
    if (char === '"' && quoted && line[i + 1] === '"') { value += '"'; i += 1 }
    else if (char === '"') quoted = !quoted
    else if (char === delimiter && !quoted) { values.push(value.trim()); value = '' }
    else value += char
  }
  values.push(value.trim())
  return values
}

function parseStatementCsv(content: string): FinancialStatementRow[] {
  const lines = content.replace(/^\uFEFF/, '').split(/\r?\n/).filter((line) => line.trim())
  if (lines.length < 2) throw new Error('Le fichier doit contenir un en-tête et au moins une ligne.')
  const delimiter = (lines[0].match(/;/g) || []).length > (lines[0].match(/,/g) || []).length ? ';' : ','
  const headers = parseCsvLine(lines[0], delimiter).map((item) => item.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[\s-]+/g, '_'))
  const find = (...names: string[]) => headers.findIndex((header) => names.includes(header))
  const refIndex = find('external_reference', 'reference', 'ref', 'reference_paiement', 'receipt')
  const amountIndex = find('amount', 'montant', 'credit')
  const currencyIndex = find('currency', 'devise')
  const dateIndex = find('transaction_date', 'date', 'date_transaction')
  const descriptionIndex = find('description', 'libelle', 'details')
  if (amountIndex < 0 || currencyIndex < 0 || dateIndex < 0) {
    throw new Error('Colonnes obligatoires : montant, devise et date. La référence est recommandée.')
  }
  return lines.slice(1).map((line, index) => {
    const values = parseCsvLine(line, delimiter)
    const rawDate = values[dateIndex] || ''
    const dateMatch = rawDate.match(/^(\d{2})\/(\d{2})\/(\d{4})$/)
    const transactionDate = dateMatch ? `${dateMatch[3]}-${dateMatch[2]}-${dateMatch[1]}` : rawDate
    const amount = (values[amountIndex] || '').replace(/[\s\u00a0]/g, '').replace(',', '.')
    const currency = (values[currencyIndex] || '').trim().toUpperCase()
    if (!amount || !currency || !transactionDate) throw new Error(`Ligne ${index + 2} incomplète.`)
    return {
      external_reference: refIndex >= 0 ? values[refIndex] : undefined,
      amount, currency, transaction_date: transactionDate,
      description: descriptionIndex >= 0 ? values[descriptionIndex] : undefined,
    }
  })
}

function money(value: number, currency: string) {
  return new Intl.NumberFormat('fr-FR', { style: 'currency', currency, maximumFractionDigits: 2 }).format(value)
}

const statusLabels: Record<string, string> = {
  MATCHED: 'Rapproché', MATCHED_BY_AMOUNT_DATE: 'Correspondance probable',
  UNMATCHED: 'Non rapproché', AMBIGUOUS: 'Ambigu',
  AMOUNT_MISMATCH: 'Montant différent', CURRENCY_MISMATCH: 'Devise différente',
  DATE_MISMATCH: 'Date différente', ALREADY_RECONCILED: 'Déjà rapproché',
}

export default function FinancialIntelligencePage() {
  const [summary, setSummary] = useState<FinancialIntelligenceSummary | null>(null)
  const [batches, setBatches] = useState<ReconciliationBatch[]>([])
  const [selectedBatch, setSelectedBatch] = useState<ReconciliationBatch | null>(null)
  const [preview, setPreview] = useState<FinancialStatementRow[]>([])
  const [sourceName, setSourceName] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)

  const refresh = useCallback(async () => {
    setError('')
    try {
      const [metrics, history] = await Promise.all([getFinancialIntelligenceSummary(), listReconciliationBatches()])
      setSummary(metrics); setBatches(history)
    } catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Chargement financier impossible.') }
  }, [])

  useEffect(() => { queueMicrotask(() => void refresh()) }, [refresh])

  async function onFileChange(file?: File) {
    if (!file) return
    setError(''); setMessage(''); setSelectedBatch(null)
    try {
      const rows = parseStatementCsv(await file.text())
      if (rows.length > 500) throw new Error('Limite de 500 lignes par import.')
      setPreview(rows); setSourceName(file.name)
      setMessage(`${rows.length} lignes prêtes à être rapprochées.`)
    } catch (cause) { setPreview([]); setError(cause instanceof Error ? cause.message : 'Lecture du CSV impossible.') }
  }

  async function submitImport() {
    if (!preview.length) return
    setBusy(true); setError(''); setMessage('')
    try {
      const batch = await importFinancialStatement(sourceName, preview)
      setSelectedBatch(batch); setPreview([])
      setMessage('Relevé importé. Les paiements EduNova n’ont pas été modifiés.')
      await refresh()
    } catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Import du relevé impossible.') }
    finally { setBusy(false) }
  }

  async function openBatch(id: string) {
    setBusy(true); setError('')
    try { setSelectedBatch(await getReconciliationBatch(id)) }
    catch (cause) { setError(cause instanceof ApiError ? cause.message : 'Lecture du rapprochement impossible.') }
    finally { setBusy(false) }
  }

  return <main className="financial-intelligence">
    <header className="financial-intelligence__header">
      <div><p className="financial-intelligence__eyebrow">Finance · Pilotage et contrôle</p><h1>Intelligence financière</h1>
        <p>Prévisions indicatives, détection d’écarts et rapprochement des relevés Mobile Money ou bancaires.</p></div>
      <button type="button" disabled={busy} onClick={() => void refresh()}>Actualiser</button>
    </header>
    {error ? <p className="financial-intelligence__error" role="alert">{error}</p> : null}
    {message ? <p className="financial-intelligence__success" role="status">{message}</p> : null}
    {summary ? <>
      <section className="financial-intelligence__panel">
        <h2>Prévision de trésorerie — scénario de tendance</h2>
        {Object.keys(summary.forecast_by_currency).length ? <div className="financial-intelligence__forecasts">
          {Object.entries(summary.forecast_by_currency).map(([currency, forecast]) => <article key={currency}>
            <h3>{currency}</h3><strong>{money(forecast.monthly_run_rate_estimate, currency)} / mois</strong>
            <span>Projection 90 jours : {money(forecast.next_90_days_run_rate_estimate, currency)}</span>
            <small>Historique actif : {forecast.historical_months_with_activity}/3 mois · Confiance : {forecast.confidence}</small>
          </article>)}
        </div> : <p>Données historiques insuffisantes pour établir une tendance de trésorerie.</p>}
        <p className="financial-intelligence__note">Cette estimation extrapole les encaissements nets des trois derniers mois complets. Elle ne représente pas le solde bancaire réel et ne tient pas lieu de budget validé.</p>
      </section>
      <section className="financial-intelligence__panel">
        <h2>Créances attendues dans les 90 jours</h2>
        {summary.receivables_due_next_90_days.length ? <div className="financial-intelligence__table-wrap"><table>
          <thead><tr><th>Mois d’échéance</th><th>Devise</th><th>Nombre de frais</th><th>Solde restant</th></tr></thead>
          <tbody>{summary.receivables_due_next_90_days.map((item, index) => <tr key={`${item.currency}-${item.due_month}-${index}`}>
            <td>{item.due_month}</td><td>{item.currency}</td><td>{item.charge_count}</td><td>{money(item.remaining, item.currency)}</td>
          </tr>)}</tbody>
        </table></div> : <p>Aucune créance future ouverte n’est enregistrée sur cette période.</p>}
      </section>
      <section className="financial-intelligence__panel">
        <h2>Anomalies et contrôles</h2>
        <div className="financial-intelligence__anomalies">
          <article><strong>{summary.anomalies.overpaid_charges}</strong><span>Frais surpayés à examiner</span></article>
          <article><strong>{summary.anomalies.payment_currency_mismatches}</strong><span>Incohérences de devise</span></article>
          <article><strong>{summary.anomalies.confirmed_payments_without_receipt_number}</strong><span>Paiements confirmés sans numéro de reçu</span></article>
        </div>
      </section>
    </> : <p>Calcul des indicateurs financiers…</p>}
    <section className="financial-intelligence__panel">
      <h2>Importer un relevé CSV</h2>
      <p className="financial-intelligence__note">Colonnes attendues : référence (facultative), montant, devise, date et description (facultative). Le rapprochement est en lecture seule : aucune écriture comptable n’est créée ou modifiée.</p>
      <label className="financial-intelligence__file">Choisir un fichier CSV<input type="file" accept=".csv,text/csv" onChange={(e) => void onFileChange(e.target.files?.[0])} /></label>
      {preview.length ? <div className="financial-intelligence__preview">
        <strong>{sourceName} · {preview.length} lignes</strong>
        <div className="financial-intelligence__table-wrap"><table><thead><tr><th>Référence</th><th>Montant</th><th>Devise</th><th>Date</th></tr></thead>
          <tbody>{preview.slice(0, 8).map((row, index) => <tr key={index}><td>{row.external_reference || '—'}</td><td>{row.amount}</td><td>{row.currency}</td><td>{row.transaction_date}</td></tr>)}</tbody></table></div>
        <button type="button" disabled={busy} onClick={() => void submitImport()}>Importer et rapprocher</button>
      </div> : null}
    </section>
    <section className="financial-intelligence__panel">
      <h2>Historique des rapprochements</h2>
      {batches.length ? <div className="financial-intelligence__batches">{batches.map((batch) => <button key={batch.id} type="button" className="financial-intelligence__batch" onClick={() => void openBatch(batch.id)}>
        <span><strong>{batch.source_name}</strong><small>{new Date(batch.created_at).toLocaleString('fr-FR')} · {batch.row_count} lignes</small></span>
        <span>{batch.matched_count} rapprochées · {batch.unmatched_count} non rapprochées · {batch.mismatch_count} écarts</span>
      </button>)}</div> : <p>Aucun relevé importé.</p>}
    </section>
    {selectedBatch?.items ? <section className="financial-intelligence__panel">
      <h2>Détail : {selectedBatch.source_name}</h2>
      <div className="financial-intelligence__table-wrap"><table><thead><tr><th>Ligne</th><th>Référence</th><th>Montant</th><th>Date</th><th>Résultat</th><th>Justification</th></tr></thead>
        <tbody>{selectedBatch.items.map((item) => <tr key={item.row_number}><td>{item.row_number}</td><td>{item.external_reference || '—'}</td>
          <td>{item.amount} {item.currency}</td><td>{item.transaction_date}</td><td>{statusLabels[item.match_status] || item.match_status}</td><td>{item.match_reason}</td></tr>)}</tbody>
      </table></div>
    </section> : null}
    <footer className="financial-intelligence__footnote">{summary?.limitations.map((item) => <small key={item}>{item}</small>)}
      <small>Les correspondances par montant/date sont des pistes à vérifier manuellement. Les anomalies ne sont pas des accusations de fraude.</small>
    </footer>
  </main>
}
