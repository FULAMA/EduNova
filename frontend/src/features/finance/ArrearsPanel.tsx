import { useCallback, useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import { formatDate, formatDateTime, formatMoney } from '../../shared/utils/format'
import type { Student } from '../students/types/student.types'
import { createArrearReminder, listArrearReminders, listArrears, type Arrear, type ArrearReminder } from './finance.service'
import { describeFinanceError } from './finance.errors'

const PAGE_SIZE = 50

export default function ArrearsPanel({ students }: { students: Student[] }) {
  const [items, setItems] = useState<Arrear[]>([])
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [selectedId, setSelectedId] = useState('')
  const [channel, setChannel] = useState('PHONE')
  const [recipient, setRecipient] = useState('')
  const [notes, setNotes] = useState('')
  const [history, setHistory] = useState<ArrearReminder[]>([])
  const [historyError, setHistoryError] = useState('')
  const selected = items.find((item) => item.charge_id === selectedId)
  const studentNames = useMemo(() => new Map(students.map((student) => [student.id, `${student.firstName} ${student.lastName}`])), [students])

  const load = useCallback(async (nextOffset: number) => {
    setLoading(true); setError('')
    try {
      const page = await listArrears(PAGE_SIZE, nextOffset)
      setItems(page.items); setTotal(page.total); setOffset(page.offset)
    } catch (reason) {
      setItems([]); setTotal(0); setError(describeFinanceError(reason, 'Les arriérés ne sont pas disponibles.'))
    } finally { setLoading(false) }
  }, [])

  // oxlint-disable-next-line react/set-state-in-effect -- initial request synchronizes the panel with its API.
  useEffect(() => { void load(0) }, [load])

  useEffect(() => {
    let active = true
    if (selectedId) listArrearReminders(selectedId).then((rows) => { if (active) setHistory(rows) }).catch((reason) => { if (active) setHistoryError(describeFinanceError(reason, 'Historique des relances indisponible.')) })
    return () => { active = false }
  }, [selectedId])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selected) return
    setBusy(true); setError(''); setNotice('')
    try {
      await createArrearReminder(selected.charge_id, { channel, recipient, notes: notes.trim() || undefined })
      setNotice('Relance consignée. Aucun SMS ni e-mail n’a été envoyé par EduNova.')
      setRecipient(''); setNotes('')
      setHistory(await listArrearReminders(selected.charge_id))
    } catch (reason) { setError(describeFinanceError(reason, 'La relance n’a pas pu être consignée.')) }
    finally { setBusy(false) }
  }

  return <section className="finance-card" aria-labelledby="finance-arrears-title">
    <div className="finance-card__heading"><h2 id="finance-arrears-title">Suivi des arriérés</h2><p className="finance-card__hint">Les montants restent séparés par devise. Une relance consignée correspond à un contact effectué manuellement.</p></div>
    <p className="finance-notice" role="note">EduNova enregistre la trace du contact, mais n’envoie aucun SMS, e-mail ni courrier.</p>
    {error ? <p className="finance-error" role="alert">{error}</p> : null}
    {notice ? <p className="finance-notice" role="status">{notice}</p> : null}
    <div className="finance-table-scroll">
      <table className="finance-table"><thead><tr><th>Élève</th><th>Frais</th><th>Échéance</th><th className="finance-table__amount">Solde dû</th><th>Relance</th></tr></thead>
        <tbody>{items.map((item) => <tr key={item.charge_id}>
          <td>{studentNames.get(item.student_id) ?? 'Élève non chargé'}</td><td>{item.description}</td><td>{item.due_date ? formatDate(item.due_date) : '—'}</td>
          <td className="finance-table__amount">{formatMoney(item.amount_remaining, item.currency)}</td>
          <td><button type="button" className="finance-button finance-button--secondary finance-button--small" aria-label={`Consigner une relance pour ${item.description}`} onClick={() => { setSelectedId(item.charge_id); setHistory([]); setHistoryError(''); setNotice(''); setError('') }}>Consigner</button></td>
        </tr>)}</tbody>
      </table>
    </div>
    {!loading && !error && items.length === 0 ? <p className="finance-empty" role="status">Aucun arriéré en retard.</p> : null}
    {loading ? <p role="status" aria-busy="true">Chargement des arriérés…</p> : null}
    {error ? <button type="button" className="finance-button finance-button--secondary" onClick={() => void load(offset)}>Réessayer</button> : null}
    {total > PAGE_SIZE ? <div className="finance-table__actions"><button className="finance-button finance-button--secondary finance-button--small" disabled={offset === 0 || loading} onClick={() => void load(Math.max(0, offset - PAGE_SIZE))}>Précédent</button><span>{offset + 1}–{Math.min(offset + items.length, total)} sur {total}</span><button className="finance-button finance-button--secondary finance-button--small" disabled={offset + PAGE_SIZE >= total || loading} onClick={() => void load(offset + PAGE_SIZE)}>Suivant</button></div> : null}
    {selected ? <div className="finance-arrears-detail" aria-labelledby="finance-reminder-title">
      <h3 id="finance-reminder-title">Consigner une relance — {studentNames.get(selected.student_id) ?? 'Élève non chargé'}</h3>
      <p>{selected.description} · Solde {formatMoney(selected.amount_remaining, selected.currency)}</p>
      <form className="finance-form" onSubmit={(event) => void submit(event)}>
        <label className="finance-field">Canal<select value={channel} onChange={(event) => setChannel(event.target.value)}><option value="PHONE">Téléphone</option><option value="SMS">SMS déjà envoyé</option><option value="EMAIL">E-mail déjà envoyé</option><option value="LETTER">Courrier déjà remis</option><option value="IN_PERSON">En personne</option></select></label>
        <label className="finance-field">Destinataire<input required maxLength={255} value={recipient} onChange={(event) => setRecipient(event.target.value)} /></label>
        <label className="finance-field finance-field--wide">Note (facultatif)<input maxLength={1000} value={notes} onChange={(event) => setNotes(event.target.value)} /></label>
        <button className="finance-button" disabled={busy}>{busy ? 'Enregistrement…' : 'Confirmer le contact effectué'}</button>
        <button type="button" className="finance-button finance-button--secondary" disabled={busy} onClick={() => setSelectedId('')}>Fermer</button>
      </form>
      {historyError ? <p className="finance-error" role="alert">{historyError}</p> : null}
      <h4>Historique consigné</h4>{history.length ? <ul>{history.map((entry) => <li key={entry.id}>{formatDateTime(entry.sent_at)} · {entry.channel} · {entry.recipient}{entry.notes ? ` · ${entry.notes}` : ''}</li>)}</ul> : <p className="finance-empty">Aucune relance consignée.</p>}
    </div> : null}
  </section>
}
