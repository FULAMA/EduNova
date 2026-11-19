import { useEffect, useState } from 'react'

import { ApiError } from '../../shared/api/client'
import { Badge } from '../../shared/components/Badge/Badge'
import { formatDateTime, formatMoney } from '../../shared/utils/format'
import { saveBlob } from '../../shared/utils/download'
import type { Student } from '../students/types/student.types'
import { describeFinanceError } from './finance.errors'
import { downloadReceiptPdf, listPayments, type Payment } from './finance.service'

import './FinancePage.css'

const PAGE_SIZE = 50

export default function PaymentJournalPanel({ students }: { students: Student[] }) {
  const [studentId, setStudentId] = useState('')
  const [receiptStatus, setReceiptStatus] = useState('')
  const [recordedFrom, setRecordedFrom] = useState('')
  const [recordedTo, setRecordedTo] = useState('')
  const [filters, setFilters] = useState({ studentId: '', receiptStatus: '', recordedFrom: '', recordedTo: '' })
  const [offset, setOffset] = useState(0)
  const [items, setItems] = useState<Payment[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [downloading, setDownloading] = useState('')

  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    void listPayments({ ...filters, limit: PAGE_SIZE, offset })
      .then((page) => {
        if (!active) return
        setItems(page.items)
        setTotal(page.total)
      })
      .catch((reason: unknown) => {
        if (!active) return
        setError(reason instanceof ApiError && reason.status === 403
          ? 'Votre rôle ne permet pas de consulter le journal financier.'
          : describeFinanceError(reason, 'Le journal des paiements est indisponible.'))
        setItems([])
        setTotal(0)
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [filters, offset])

  async function download(payment: Payment) {
    setDownloading(payment.receipt_number)
    setError('')
    try {
      const blob = await downloadReceiptPdf(payment.receipt_number)
      saveBlob(blob, `recu-${payment.receipt_number.replace(/[^\w.-]/g, '_')}.pdf`)
    } catch (reason) {
      setError(describeFinanceError(reason, 'Le reçu PDF n’a pas pu être téléchargé.'))
    } finally {
      setDownloading('')
    }
  }

  function applyFilters(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setOffset(0)
    setFilters({ studentId, receiptStatus, recordedFrom, recordedTo })
  }

  const studentNames = new Map(students.map((student) => [student.id, `${student.firstName} ${student.lastName}`]))
  const lastPageStart = Math.max(0, Math.ceil(total / PAGE_SIZE) - 1) * PAGE_SIZE

  return (
    <section className="finance-card" aria-labelledby="finance-journal-title">
      <h2 id="finance-journal-title">Journal des paiements</h2>
      <p className="finance-card__hint">Historique transversal filtrable et paginé. Les montants restent affichés dans leur devise d’origine.</p>
      <form className="finance-form" aria-label="Filtres du journal des paiements" onSubmit={applyFilters}>
        <label className="finance-field">Élève
          <select value={studentId} onChange={(event) => setStudentId(event.target.value)}>
            <option value="">Tous les élèves</option>
            {students.map((student) => <option key={student.id} value={student.id}>{student.firstName} {student.lastName}</option>)}
          </select>
        </label>
        <label className="finance-field">État du reçu
          <select value={receiptStatus} onChange={(event) => setReceiptStatus(event.target.value)}>
            <option value="">Tous les états</option>
            <option value="ISSUED">Émis</option>
            <option value="REVERSED">Corrigé</option>
          </select>
        </label>
        <label className="finance-field">Du
          <input type="date" value={recordedFrom} max={recordedTo || undefined} onChange={(event) => setRecordedFrom(event.target.value)} />
        </label>
        <label className="finance-field">Au
          <input type="date" value={recordedTo} min={recordedFrom || undefined} onChange={(event) => setRecordedTo(event.target.value)} />
        </label>
        <button type="submit" className="finance-button">Filtrer</button>
      </form>

      {error ? <p className="finance-error" role="alert">{error}</p> : null}
      {loading ? <p role="status" aria-busy="true">Chargement du journal…</p> : null}
      {!loading && !error && items.length === 0 ? <p className="finance-empty" role="status">Aucun paiement ne correspond à ces filtres.</p> : null}
      {!loading && items.length > 0 ? (
        <>
          <div className="finance-table-scroll">
            <table className="finance-table">
              <thead><tr><th scope="col">Date</th><th scope="col">Élève</th><th scope="col">Reçu</th><th scope="col" className="finance-table__amount">Montant</th><th scope="col">État</th><th scope="col">Document</th></tr></thead>
              <tbody>{items.map((payment) => (
                <tr key={payment.id}>
                  <td>{formatDateTime(payment.recorded_at)}</td>
                  <td>{studentNames.get(payment.student_id) ?? 'Élève non chargé'}</td>
                  <td>{payment.receipt_number}</td>
                  <td className="finance-table__amount">{formatMoney(payment.amount, payment.currency)}</td>
                  <td>{payment.receipt_status === 'REVERSED' ? <Badge variant="danger">Corrigé</Badge> : <Badge>{payment.receipt_status}</Badge>}</td>
                  <td><button type="button" className="finance-button finance-button--secondary finance-button--small" disabled={downloading === payment.receipt_number} onClick={() => void download(payment)}>{downloading === payment.receipt_number ? 'Téléchargement…' : 'Reçu PDF'}</button></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
          <nav className="finance-journal-pagination" aria-label="Pagination du journal des paiements">
            <span>{total === 0 ? '0 paiement' : `${offset + 1}–${Math.min(offset + items.length, total)} sur ${total}`}</span>
            <button type="button" className="finance-button finance-button--secondary finance-button--small" disabled={loading || offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}>Précédent</button>
            <button type="button" className="finance-button finance-button--secondary finance-button--small" disabled={loading || offset + PAGE_SIZE >= total} onClick={() => setOffset(Math.min(offset + PAGE_SIZE, lastPageStart))}>Suivant</button>
          </nav>
        </>
      ) : null}
    </section>
  )
}
