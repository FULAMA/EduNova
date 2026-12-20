import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import { saveBlob } from '../../shared/utils/download'
import { describeFinanceError } from './finance.errors'
import { downloadFeeReport, getFeeReportFilters, type Currency } from './finance.service'

export default function FeeReportPanel() {
  const [filters, setFilters] = useState<Awaited<ReturnType<typeof getFeeReportFilters>> | null>(null)
  const [yearId, setYearId] = useState('')
  const [periodId, setPeriodId] = useState('')
  const [classId, setClassId] = useState('')
  const [feeId, setFeeId] = useState('')
  const [status, setStatus] = useState('')
  const [currency, setCurrency] = useState<Currency | ''>('')
  const [matricule, setMatricule] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    void getFeeReportFilters()
      .then((loaded) => {
        if (!active) return
        setFilters(loaded)
      })
      .catch((reason: unknown) => { if (active) setError(describeFinanceError(reason, 'Les filtres du rapport sont indisponibles.')) })
    return () => { active = false }
  }, [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true); setError('')
    try {
      const blob = await downloadFeeReport({
        ...(yearId ? { academic_year_id: yearId } : {}),
        ...(periodId ? { academic_period_id: periodId } : {}),
        ...(classId ? { class_id: classId } : {}),
        ...(feeId ? { fee_type_id: feeId } : {}),
        ...(status ? { status } : {}), ...(currency ? { currency } : {}),
        ...(matricule.trim() ? { registration_number: matricule.trim() } : {}),
      })
      saveBlob(blob, 'rapport-frais-edunova.pdf')
    } catch (reason) {
      setError(describeFinanceError(reason, 'Le rapport PDF n’a pas pu être téléchargé.'))
    } finally { setBusy(false) }
  }

  return (
    <section className="finance-card" aria-labelledby="fee-report-title">
      <div className="finance-card__heading">
        <h2 id="fee-report-title">Rapport des frais</h2>
        <p className="finance-card__hint">Filtrez la situation des élèves puis exportez un PDF avec le matricule, les montants, l’identifiant et le logo de l’établissement.</p>
      </div>
      {error ? <p className="finance-error" role="alert">{error}</p> : null}
      <form className="finance-form" onSubmit={submit}>
        <label className="finance-field">Année scolaire
          <select value={yearId} onChange={(event) => setYearId(event.target.value)}><option value="">Toutes</option>{(filters?.years ?? []).map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</select>
        </label>
        <label className="finance-field">Période
          <select value={periodId} onChange={(event) => setPeriodId(event.target.value)}><option value="">Toutes</option>{(filters?.periods ?? []).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
        </label>
        <label className="finance-field">Classe
          <select value={classId} onChange={(event) => setClassId(event.target.value)}><option value="">Toutes</option>{(filters?.classes ?? []).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
        </label>
        <label className="finance-field">Frais
          <select value={feeId} onChange={(event) => setFeeId(event.target.value)}><option value="">Tous</option>{(filters?.fees ?? []).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
        </label>
        <label className="finance-field">Statut
          <select value={status} onChange={(event) => setStatus(event.target.value)}><option value="">Tous</option><option>À payer</option><option>Partiellement payé</option><option>En ordre</option><option>En retard</option><option>Exonéré</option></select>
        </label>
        <label className="finance-field">Devise
          <select value={currency} onChange={(event) => setCurrency(event.target.value as Currency | '')}><option value="">Toutes</option><option value="USD">USD</option><option value="CDF">CDF</option></select>
        </label>
        <label className="finance-field">Matricule
          <input maxLength={80} value={matricule} onChange={(event) => setMatricule(event.target.value)} />
        </label>
        <button type="submit" className="finance-button" disabled={busy}>{busy ? 'Préparation…' : 'Exporter le PDF filtré'}</button>
      </form>
    </section>
  )
}
