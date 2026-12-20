import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import { Badge, type BadgeVariant } from '../../shared/components/Badge/Badge'
import { formatMoney } from '../../shared/utils/format'
import { listAcademicClasses } from '../classes/classes.service'
import type { AcademicClass } from '../classes/classes.service'
import { listAcademicPeriods } from '../academic-catalogues/academic-catalogue.service'
import type { AcademicPeriod } from '../academic-catalogues/academic-catalogue.service'
import { describeFinanceError } from './finance.errors'
import {
  assignFeeTypeToClass,
  createFeeType,
  listFeeTypes,
  updateFeeTypeStatus,
  type Currency,
  type FeeType,
} from './finance.service'

import './FinancePage.css'

type FeeCatalogPanelProps = {
  canManage: boolean
  onAssigned?: (classId: string) => void
}

type PendingAction = { id: string; kind: 'assign-class' | 'archive' | 'publish-assign' }

const STATUS: Record<string, { label: string; variant: BadgeVariant }> = {
  DRAFT: { label: 'Brouillon', variant: 'default' },
  PUBLISHED: { label: 'Publié', variant: 'success' },
  ARCHIVED: { label: 'Archivé', variant: 'warning' },
}

export default function FeeCatalogPanel({ canManage, onAssigned }: FeeCatalogPanelProps) {
  const [items, setItems] = useState<FeeType[]>([])
  const [classes, setClasses] = useState<AcademicClass[]>([])
  const [periods, setPeriods] = useState<AcademicPeriod[]>([])
  const [classId, setClassId] = useState('')
  const [periodId, setPeriodId] = useState('')
  const [dueDate, setDueDate] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [pending, setPending] = useState<PendingAction | null>(null)

  const [name, setName] = useState('')
  const [category, setCategory] = useState('')
  const [description, setDescription] = useState('')
  const [amount, setAmount] = useState('')
  const [currency, setCurrency] = useState<Currency>('USD')

  const refresh = useCallback(async () => {
    try {
      setItems(await listFeeTypes())
    } catch (reason) {
      setError(describeFinanceError(reason, 'Catalogue indisponible.'))
    }
  }, [])

  useEffect(() => {
    let active = true
    void Promise.all([listFeeTypes(), ...(canManage ? [listAcademicClasses(), listAcademicPeriods()] : [])])
      .then((loaded) => {
        if (!active) return
        setItems(loaded[0] as FeeType[])
        if (canManage) {
          const classList = loaded[1] as AcademicClass[]
          const periodList = loaded[2] as AcademicPeriod[]
          setClasses(classList.filter((item) => item.active))
          setPeriods(periodList)
          setClassId(classList.find((item) => item.active)?.id ?? '')
          setPeriodId(periodList[0]?.id ?? '')
        }
      })
      .catch((reason: unknown) => {
        if (active) setError(describeFinanceError(reason, 'Catalogue indisponible.'))
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [canManage])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!classId || !periodId) {
      setError('Choisissez une classe et une période scolaire avant de créer ce frais.')
      return
    }
    setBusy(true); setError(''); setNotice('')
    try {
      const created = await createFeeType({
        name, category, amount, currency, description,
        academic_period_id: periodId, applicability: 'CLASS', target_class_id: classId,
        ...(dueDate ? { due_date: dueDate } : {}),
      })
      await updateFeeTypeStatus(created.id, 'PUBLISHED')
      const assignment = await assignFeeTypeToClass(created.id, classId, periodId)
      setNotice(`Frais « ${created.name} » affecté à ${assignment.assigned_count} élève(s) de ${classes.find((item) => item.id === classId)?.name ?? 'la classe choisie'} ; ${assignment.already_assigned_count} déjà attribué(s).`)
      setName(''); setCategory(''); setDescription(''); setAmount(''); setDueDate('')
      onAssigned?.(classId)
      await refresh()
    } catch (reason) {
      setError(describeFinanceError(reason, 'Le frais a été créé mais n’a pas pu être affecté à toute la classe. Vérifiez le catalogue et relancez l’attribution si nécessaire.'))
      await refresh()
    } finally {
      setBusy(false)
    }
  }

  async function confirmPending() {
    if (!pending) return
    const selected = items.find((item) => item.id === pending.id)
    if (!selected) return
    setBusy(true); setError(''); setNotice('')
    try {
      if (pending.kind === 'archive') {
        const updated = await updateFeeTypeStatus(selected.id, 'ARCHIVED')
        setNotice(`Frais « ${updated.name} » archivé.`)
      } else {
        if (pending.kind === 'publish-assign') await updateFeeTypeStatus(selected.id, 'PUBLISHED')
        const assignment = await assignFeeTypeToClass(
          selected.id,
          selected.target_class_id ?? classId,
          selected.academic_period_id ?? periodId,
        )
        const className = classes.find((item) => item.id === assignment.class_id)?.name ?? 'la classe choisie'
        setNotice(`${assignment.assigned_count} frais attribué(s) à ${className} ; ${assignment.already_assigned_count} déjà attribué(s).`)
        onAssigned?.(assignment.class_id)
      }
      await refresh()
    } catch (reason) {
      setError(describeFinanceError(reason, 'Le frais n’a pas pu être publié ou attribué.'))
      await refresh()
    } finally {
      setPending(null)
      setBusy(false)
    }
  }

  return (
    <section className="finance-card" aria-labelledby="fee-catalog-title">
      <div className="finance-card__heading">
        <h2 id="fee-catalog-title">Catalogue de frais</h2>
        <p className="finance-card__hint">
          {canManage
            ? 'Créez un frais pour une classe et une période. Après publication, il est affecté à tous les élèves actifs de cette classe.'
            : 'Consultation seule : la gestion du catalogue est réservée à l’administration et à la direction.'}
        </p>
      </div>

      {notice ? <p className="finance-notice" role="status">{notice}</p> : null}
      {error ? <p className="finance-error" role="alert">{error}</p> : null}

      {canManage ? (
        <form className="finance-form" aria-label="Créer un frais pour une classe" onSubmit={submit}>
          <label className="finance-field">Nom du frais
            <input required maxLength={120} value={name} onChange={(event) => setName(event.target.value)} />
          </label>
          <label className="finance-field">Catégorie
            <input required maxLength={80} value={category} onChange={(event) => setCategory(event.target.value)} />
          </label>
          <label className="finance-field">Montant par élève
            <input required type="number" min="0.01" step="0.01" value={amount} onChange={(event) => setAmount(event.target.value)} />
          </label>
          <label className="finance-field">Devise
            <select value={currency} onChange={(event) => setCurrency(event.target.value as Currency)}>
              <option value="USD">USD</option><option value="CDF">CDF</option>
            </select>
          </label>
          <label className="finance-field">Classe
            <select required value={classId} onChange={(event) => setClassId(event.target.value)}>
              <option value="">Choisir une classe</option>
              {classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select>
          </label>
          <label className="finance-field">Période scolaire
            <select required value={periodId} onChange={(event) => setPeriodId(event.target.value)}>
              <option value="">Choisir une période</option>
              {periods.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select>
          </label>
          <label className="finance-field">Échéance (facultatif)
            <input type="date" value={dueDate} onChange={(event) => setDueDate(event.target.value)} />
          </label>
          <label className="finance-field finance-field--wide">Description (facultatif)
            <input maxLength={500} value={description} onChange={(event) => setDescription(event.target.value)} />
          </label>
          <button type="submit" className="finance-button" disabled={busy || !classes.length || !periods.length}>{busy ? 'Affectation en cours…' : 'Créer et affecter aux élèves'}</button>
        </form>
      ) : null}

      {loading ? (
        <p role="status" aria-busy="true">Chargement du catalogue…</p>
      ) : items.length === 0 ? (
        <p className="finance-empty" role="status">Aucun type de frais configuré.</p>
      ) : (
        <div className="finance-table-scroll">
          <table className="finance-table">
            <thead><tr><th scope="col">Frais</th><th scope="col">Classe</th><th scope="col">Échéance</th><th scope="col" className="finance-table__amount">Montant</th><th scope="col">Statut</th>{canManage ? <th scope="col">Actions</th> : null}</tr></thead>
            <tbody>
              {items.map((item) => {
                const state = STATUS[item.status] ?? { label: item.status, variant: 'default' as BadgeVariant }
                const active = pending?.id === item.id ? pending : null
                const targetClass = classes.find((candidate) => candidate.id === item.target_class_id)
                return (
                  <tr key={item.id}>
                    <td>{item.name}</td><td>{targetClass?.name ?? '—'}</td><td>{item.due_date ?? '—'}</td>
                    <td className="finance-table__amount">{formatMoney(item.amount, item.currency)}</td><td><Badge variant={state.variant}>{state.label}</Badge></td>
                    {canManage ? <td className="finance-table__actions">
                      {active ? <span className="finance-confirm"><span>{active.kind === 'archive' ? 'Archiver ce frais ?' : active.kind === 'publish-assign' ? 'Publier et attribuer à toute la classe ?' : 'Attribuer à toute la classe ?'}</span>
                        <button type="button" className="finance-button finance-button--small" disabled={busy} onClick={() => void confirmPending()}>Confirmer</button>
                        <button type="button" className="finance-button finance-button--secondary finance-button--small" disabled={busy} onClick={() => setPending(null)}>Annuler</button>
                      </span> : item.status === 'DRAFT' ? <button type="button" className="finance-button finance-button--secondary finance-button--small" disabled={busy || !item.target_class_id || !item.academic_period_id} onClick={() => setPending({ id: item.id, kind: 'publish-assign' })}>Publier et attribuer</button>
                        : item.status === 'PUBLISHED' ? <><button type="button" className="finance-button finance-button--secondary finance-button--small" disabled={busy || !item.target_class_id || !item.academic_period_id} onClick={() => setPending({ id: item.id, kind: 'assign-class' })}>Attribuer la classe</button>
                          <button type="button" className="finance-button finance-button--secondary finance-button--small" disabled={busy} onClick={() => setPending({ id: item.id, kind: 'archive' })}>Archiver</button></> : null}
                    </td> : null}
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
