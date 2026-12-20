import { useCallback, useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'

import { Badge } from '../../shared/components/Badge/Badge'
import { saveBlob } from '../../shared/utils/download'
import { formatMoney } from '../../shared/utils/format'
import { describeFinanceError } from './finance.errors'
import {
  confirmPayrollDisbursement,
  correctPayrollDisbursement,
  createPayrollRun,
  downloadPayrollReport,
  downloadPayslip,
  listPayrollRuns,
  listPayrollStaff,
  publishPayrollRun,
  updateDraftPayrollLine,
  type Currency,
  type PayrollLine,
  type PayrollRun,
  type PayrollStaff,
} from './finance.service'

type PayrollPanelProps = { canManage: boolean; canEnter: boolean }
type NetEntry = { amount: string; currency: Currency }
type PendingCash = { line: PayrollLine; amount: string; key: string }
type DraftEdit = { amount: string; currency: Currency; reason: string }

function newKey() {
  return typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
    ? crypto.randomUUID()
    : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`
}

const statusLabels: Record<PayrollLine['payment_status'], string> = {
  A_PAYER: 'À payer', PARTIELLEMENT_PAYE: 'Partiellement payé', EN_ORDRE: 'En ordre',
}

export default function PayrollPanel({ canManage, canEnter }: PayrollPanelProps) {
  const [staff, setStaff] = useState<PayrollStaff[]>([])
  const [runs, setRuns] = useState<PayrollRun[]>([])
  const [selectedRunId, setSelectedRunId] = useState('')
  const [entries, setEntries] = useState<Record<string, NetEntry>>({})
  const [payoutAmounts, setPayoutAmounts] = useState<Record<string, string>>({})
  const [draftEdits, setDraftEdits] = useState<Record<string, DraftEdit>>({})
  const [label, setLabel] = useState('')
  const [periodStart, setPeriodStart] = useState('')
  const [periodEnd, setPeriodEnd] = useState('')
  const [pendingCash, setPendingCash] = useState<PendingCash | null>(null)
  const [correction, setCorrection] = useState<{ id: string; reason: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const refresh = useCallback(async () => {
    const [loadedStaff, loadedRuns] = await Promise.all([listPayrollStaff(), listPayrollRuns()])
    setStaff(loadedStaff)
    setRuns(loadedRuns)
    setSelectedRunId((current) => current || loadedRuns[0]?.id || '')
  }, [])

  useEffect(() => {
    let active = true
    void Promise.all([listPayrollStaff(), listPayrollRuns()])
      .then(([loadedStaff, loadedRuns]) => {
        if (!active) return
        setStaff(loadedStaff); setRuns(loadedRuns); setSelectedRunId(loadedRuns[0]?.id ?? '')
      })
      .catch((reason: unknown) => { if (active) setError(describeFinanceError(reason, 'La paie du personnel est temporairement indisponible.')) })
    return () => { active = false }
  }, [])

  const selectedRun = useMemo(() => runs.find((run) => run.id === selectedRunId), [runs, selectedRunId])

  async function createRun(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const lines = staff.flatMap((person) => {
      const entry = entries[person.id]
      return entry?.amount.trim() && Number(entry.amount) > 0
        ? [{ staff_profile_id: person.id, net_amount: entry.amount, currency: entry.currency }]
        : []
    })
    if (!lines.length) { setError('Saisissez le net à payer d’au moins un employé.'); return }
    setBusy(true); setError(''); setNotice('')
    try {
      const created = await createPayrollRun({ label, period_start: periodStart, period_end: periodEnd, lines })
      setLabel(''); setPeriodStart(''); setPeriodEnd(''); setEntries({})
      await refresh(); setSelectedRunId(created.id)
      setNotice(`Période « ${created.label} » créée en brouillon. Publiez-la pour commencer les versements.`)
    } catch (reason) { setError(describeFinanceError(reason, 'La période de paie n’a pas pu être créée.')) }
    finally { setBusy(false) }
  }

  async function publish(run: PayrollRun) {
    setBusy(true); setError(''); setNotice('')
    try {
      await publishPayrollRun(run.id); await refresh()
      setNotice(`Période « ${run.label} » publiée. Les versements en espèces peuvent être confirmés.`)
    } catch (reason) { setError(describeFinanceError(reason, 'La période n’a pas pu être publiée.')) }
    finally { setBusy(false) }
  }

  async function updateDraftLine(line: PayrollLine) {
    const edit = draftEdits[line.id] ?? { amount: line.net_amount, currency: line.currency, reason: '' }
    if (!edit.reason.trim()) { setError('Indiquez le motif de la modification du net.'); return }
    setBusy(true); setError(''); setNotice('')
    try {
      await updateDraftPayrollLine(line.id, { net_amount: edit.amount, currency: edit.currency, reason: edit.reason })
      setDraftEdits((current) => { const next = { ...current }; delete next[line.id]; return next })
      await refresh(); setNotice(`Net de ${line.first_name} ${line.last_name} mis à jour et tracé.`)
    } catch (reason) { setError(describeFinanceError(reason, 'Le net ne peut plus être modifié après publication.')) }
    finally { setBusy(false) }
  }

  function reviewCash(line: PayrollLine) {
    const amount = payoutAmounts[line.id] || line.amount_remaining
    if (!Number.isFinite(Number(amount)) || Number(amount) <= 0 || Number(amount) > Number(line.amount_remaining)) {
      setError('Le versement doit être positif et ne pas dépasser le solde restant.')
      return
    }
    setError(''); setPendingCash({ line, amount, key: newKey() })
  }

  async function confirmCash() {
    if (!pendingCash) return
    setBusy(true); setError('')
    try {
      await confirmPayrollDisbursement(pendingCash.line.id, {
        amount: pendingCash.amount, currency: pendingCash.line.currency, idempotency_key: pendingCash.key,
      })
      setNotice(`Versement confirmé : ${formatMoney(pendingCash.amount, pendingCash.line.currency)} pour ${pendingCash.line.first_name} ${pendingCash.line.last_name}.`)
      setPayoutAmounts((current) => ({ ...current, [pendingCash.line.id]: '' }))
      setPendingCash(null); await refresh()
    } catch (reason) { setError(describeFinanceError(reason, 'Le versement n’a pas pu être confirmé.')) }
    finally { setBusy(false) }
  }

  async function reverseCash(disbursementId: string) {
    if (!correction?.reason.trim()) { setError('Indiquez le motif de la correction.'); return }
    setBusy(true); setError('')
    try {
      await correctPayrollDisbursement(disbursementId, correction.reason)
      setCorrection(null); await refresh(); setNotice('Correction du versement ajoutée à l’historique.')
    } catch (reason) { setError(describeFinanceError(reason, 'La correction n’a pas pu être enregistrée.')) }
    finally { setBusy(false) }
  }

  async function downloadReport(runId: string) {
    setError('')
    try { saveBlob(await downloadPayrollReport(runId), `paie-${runId}.pdf`) }
    catch (reason) { setError(describeFinanceError(reason, 'Le rapport PDF n’a pas pu être téléchargé.')) }
  }

  async function downloadStatement(runId: string, line: PayrollLine) {
    setError('')
    try { saveBlob(await downloadPayslip(runId, line.id), `fiche-paie-${line.staff_code || line.id}.pdf`) }
    catch (reason) { setError(describeFinanceError(reason, 'La fiche de paie n’a pas pu être téléchargée.')) }
  }

  return (
    <section className="finance-card" aria-labelledby="payroll-title">
      <div className="finance-card__heading">
        <h2 id="payroll-title">Paie du personnel</h2>
        <p className="finance-card__hint">Saisissez le net dû par employé et par période. Les versements partiels en espèces sont confirmés par la caisse et suivis jusqu’au solde.</p>
      </div>
      <p className="finance-card__hint">Aucun brut ni retenue légale n’est calculé automatiquement; le montant net est celui validé par l’administration.</p>
      {notice ? <p className="finance-notice" role="status">{notice}</p> : null}
      {error ? <p className="finance-error" role="alert">{error}</p> : null}

      {canManage ? (
        <form className="finance-form" aria-label="Créer une période de paie" onSubmit={(event) => void createRun(event)}>
          <label className="finance-field">Période de paie<input required maxLength={120} placeholder="Ex. Décembre 2026" value={label} onChange={(event) => setLabel(event.target.value)} /></label>
          <label className="finance-field">Du<input required type="date" value={periodStart} onChange={(event) => setPeriodStart(event.target.value)} /></label>
          <label className="finance-field">Au<input required type="date" min={periodStart || undefined} value={periodEnd} onChange={(event) => setPeriodEnd(event.target.value)} /></label>
          <div className="finance-table-scroll finance-field--wide">
            <table className="finance-table"><thead><tr><th>Employé</th><th>Matricule</th><th>Fonction</th><th>Net de la période</th><th>Devise</th></tr></thead>
              <tbody>{staff.map((person) => {
                const entry = entries[person.id] ?? { amount: '', currency: 'USD' as Currency }
                return <tr key={person.id}>
                  <td>{person.first_name} {person.last_name}</td><td>{person.staff_code || '—'}</td><td>{person.position}</td>
                  <td><input aria-label={`Net à payer à ${person.first_name} ${person.last_name}`} type="number" min="0.01" step="0.01" value={entry.amount} onChange={(event) => setEntries((current) => ({ ...current, [person.id]: { ...entry, amount: event.target.value } }))} /></td>
                  <td><select aria-label={`Devise de ${person.first_name} ${person.last_name}`} value={entry.currency} onChange={(event) => setEntries((current) => ({ ...current, [person.id]: { ...entry, currency: event.target.value as Currency } }))}><option value="USD">USD</option><option value="CDF">CDF</option></select></td>
                </tr>
              })}</tbody>
            </table>
            {staff.length === 0 ? <p className="finance-empty">Aucun dossier professionnel actif. Ajoutez les employés dans Ressources humaines.</p> : null}
          </div>
          <button type="submit" className="finance-button" disabled={busy || staff.length === 0}>Créer la période en brouillon</button>
        </form>
      ) : null}

      <div className="finance-form">
        <label className="finance-field finance-field--narrow">Période enregistrée
          <select value={selectedRunId} onChange={(event) => setSelectedRunId(event.target.value)}><option value="">Choisir une période</option>{runs.map((run) => <option key={run.id} value={run.id}>{run.label} · {run.status === 'DRAFT' ? 'Brouillon' : 'Publiée'}</option>)}</select>
        </label>
        {selectedRun ? <>
          {selectedRun.status === 'DRAFT' && canManage ? <button className="finance-button" type="button" disabled={busy} onClick={() => void publish(selectedRun)}>Publier la paie</button> : null}
          {selectedRun.status === 'PUBLISHED' ? <button className="finance-button finance-button--secondary" type="button" disabled={busy} onClick={() => void downloadReport(selectedRun.id)}>Exporter le registre PDF</button> : null}
        </> : null}
      </div>

      {selectedRun ? (
        <div className="finance-table-scroll">
          <table className="finance-table"><thead><tr><th>Employé</th><th>Net dû</th><th>Payé</th><th>Solde</th><th>Statut</th><th>Fiche</th>{selectedRun.status === 'PUBLISHED' && canEnter ? <th>Versement espèces</th> : null}</tr></thead>
            <tbody>{selectedRun.lines.map((line) => <tr key={line.id}>
              <td>{line.first_name} {line.last_name}<br /><small>{line.staff_code || line.position}</small></td>
              <td>{selectedRun.status === 'DRAFT' && canManage ? (() => {
                const edit = draftEdits[line.id] ?? { amount: line.net_amount, currency: line.currency, reason: '' }
                return <div className="finance-payroll-action finance-payroll-edit">
                  <input aria-label={`Net à payer pour ${line.first_name} ${line.last_name}`} type="number" min="0.01" step="0.01" value={edit.amount} onChange={(event) => setDraftEdits((current) => ({ ...current, [line.id]: { ...edit, amount: event.target.value } }))} />
                  <select aria-label={`Devise nette de ${line.first_name} ${line.last_name}`} value={edit.currency} onChange={(event) => setDraftEdits((current) => ({ ...current, [line.id]: { ...edit, currency: event.target.value as Currency } }))}><option value="USD">USD</option><option value="CDF">CDF</option></select>
                  <input aria-label={`Motif net pour ${line.first_name} ${line.last_name}`} maxLength={500} placeholder="Motif de modification" value={edit.reason} onChange={(event) => setDraftEdits((current) => ({ ...current, [line.id]: { ...edit, reason: event.target.value } }))} />
                  <button type="button" className="finance-button finance-button--secondary finance-button--small" disabled={busy} onClick={() => void updateDraftLine(line)}>Enregistrer</button>
                </div>
              })() : formatMoney(line.net_amount, line.currency)}</td><td>{formatMoney(line.amount_paid, line.currency)}</td><td>{formatMoney(line.amount_remaining, line.currency)}</td>
              <td><Badge variant={line.payment_status === 'EN_ORDRE' ? 'success' : line.payment_status === 'PARTIELLEMENT_PAYE' ? 'warning' : 'default'}>{statusLabels[line.payment_status]}</Badge></td>
              <td><button type="button" className="finance-button finance-button--secondary finance-button--small" disabled={busy} onClick={() => void downloadStatement(selectedRun.id, line)}>PDF</button></td>
              {selectedRun.status === 'PUBLISHED' && canEnter ? <td>
                {line.amount_remaining !== '0' && Number(line.amount_remaining) > 0 ? <div className="finance-payroll-action">
                  <input aria-label={`Montant espèces pour ${line.first_name} ${line.last_name}`} type="number" min="0.01" step="0.01" max={line.amount_remaining} placeholder={line.amount_remaining} value={payoutAmounts[line.id] ?? ''} onChange={(event) => setPayoutAmounts((current) => ({ ...current, [line.id]: event.target.value }))} />
                  <button type="button" className="finance-button finance-button--secondary finance-button--small" disabled={busy} onClick={() => reviewCash(line)}>Vérifier</button>
                </div> : <span>Soldé</span>}
                {line.disbursements.length ? <details className="finance-payroll-history"><summary>Historique ({line.disbursements.length})</summary>
                  {line.disbursements.map((entry) => <div key={entry.id} className="finance-payroll-history__item">
                    <span>{formatMoney(entry.amount, entry.currency)} · {new Date(entry.confirmed_at).toLocaleDateString('fr-FR')} · {entry.receipt_number}{entry.reversed ? ' · Corrigé' : ''}</span>
                    {canManage && !entry.reversed ? <button type="button" className="finance-button finance-button--secondary finance-button--small" onClick={() => setCorrection({ id: entry.id, reason: '' })}>Corriger</button> : null}
                    {correction?.id === entry.id ? <form onSubmit={(event) => { event.preventDefault(); void reverseCash(entry.id) }}>
                      <input required maxLength={500} aria-label="Motif de correction" placeholder="Motif de correction" value={correction.reason} onChange={(event) => setCorrection({ id: entry.id, reason: event.target.value })} />
                      <button className="finance-button finance-button--small" type="submit" disabled={busy}>Confirmer la correction</button>
                    </form> : null}
                  </div>)}
                </details> : null}
              </td> : null}
            </tr>)}</tbody>
          </table>
        </div>
      ) : <p className="finance-empty" role="status">Aucune période de paie sélectionnée.</p>}

      {pendingCash ? <div className="finance-confirm finance-confirm--block" role="alertdialog" aria-label="Confirmer le versement espèces">
        <span>Confirmer la remise de {formatMoney(pendingCash.amount, pendingCash.line.currency)} à {pendingCash.line.first_name} {pendingCash.line.last_name} ? Le versement sera inscrit à l’historique.</span>
        <button type="button" className="finance-button finance-button--small" disabled={busy} onClick={() => void confirmCash()}>Confirmer l’encaissement</button>
        <button type="button" className="finance-button finance-button--secondary finance-button--small" disabled={busy} onClick={() => setPendingCash(null)}>Annuler</button>
      </div> : null}
    </section>
  )
}
