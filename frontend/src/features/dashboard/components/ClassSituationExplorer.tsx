import { useState } from 'react'
import { Link } from 'react-router-dom'
import { canAccess } from '../../auth/permissions'
import { formatMoney } from '../../../shared/utils/format'
import type { Currency, DirectionDashboardData } from '../types/dashboard.types'
import { DashboardGlyph } from './DashboardGlyph'
import './ClassSituationExplorer.css'

type Mode = 'students' | 'finance'
type Row = {
  id: string
  name: string
  students: number
  expected: string
  paid: string
  remaining: string
  progress: number
  order: number
}

export function ClassSituationExplorer({ data, role }: { data: DirectionDashboardData; role?: string }) {
  const [mode, setMode] = useState<Mode>('students')
  const [currency, setCurrency] = useState<Currency>('USD')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [expanded, setExpanded] = useState(false)

  if (data.academic_available === false) return null

  const financeAvailable = data.finance_available !== false
  const effectiveMode = financeAvailable ? mode : 'students'
  const currencies = Array.from(new Set(
    financeAvailable ? data.financial_by_class.flatMap((item) => item.expected.map((entry) => entry.currency)) : [],
  )).sort()
  const activeCurrency = currencies.includes(currency) ? currency : currencies[0]
  const financeById = new Map(data.financial_by_class.map((item) => [item.class_id ?? 'unassigned', item]))
  const headcountById = new Map(data.headcount_by_class.map((item) => [item.class_id, item.active_students]))
  const maxStudents = Math.max(1, ...data.headcount_by_class.map((item) => item.active_students))

  const rows: Row[] = effectiveMode === 'students'
    ? data.headcount_by_class.map((item) => ({
      id: item.class_id, name: item.class_name, students: item.active_students,
      expected: '0', paid: '0', remaining: '0',
      progress: item.active_students / maxStudents * 100, order: item.active_students,
    }))
    : data.financial_by_class.flatMap((item) => {
      const expected = item.expected.find((entry) => entry.currency === activeCurrency)
      if (!expected || Number(expected.amount) <= 0) return []
      const paid = item.paid.find((entry) => entry.currency === activeCurrency)?.amount ?? '0'
      const remaining = item.remaining.find((entry) => entry.currency === activeCurrency)?.amount ?? '0'
      const id = item.class_id ?? 'unassigned'
      return [{
        id, name: item.class_id ? item.class_name : 'Sans classe de référence',
        students: headcountById.get(id) ?? 0,
        expected: String(expected.amount), paid: String(paid), remaining: String(remaining),
        progress: Math.max(0, Math.min(100, Number(paid) / Number(expected.amount) * 100)),
        order: Number(remaining),
      }]
    })

  rows.sort((a, b) => b.order - a.order || a.name.localeCompare(b.name, 'fr'))
  const selected = rows.find((item) => item.id === selectedId) ?? rows[0]
  const selectedFinance = selected ? financeById.get(selected.id) : undefined

  function changeMode(next: Mode) {
    setMode(next)
    setSelectedId(null)
    setExpanded(false)
  }

  return (
    <section className="class-explorer" aria-labelledby="class-explorer-title">
      <div className="class-explorer__header">
        <div>
          <p className="class-explorer__eyebrow">Vue interactive</p>
          <h2 id="class-explorer-title">Explorer les classes</h2>
          <p>Sélectionnez une classe pour voir sa situation.</p>
        </div>
        <div className="class-explorer__controls">
          <div className="class-explorer__tabs" aria-label="Indicateur à afficher">
            <button type="button" aria-pressed={effectiveMode === 'students'} onClick={() => changeMode('students')}>
              <DashboardGlyph name="students" /> Effectifs
            </button>
            <button type="button" aria-pressed={effectiveMode === 'finance'} disabled={!financeAvailable}
              onClick={() => changeMode('finance')}>
              <DashboardGlyph name="finance" /> Finances
            </button>
          </div>
          {effectiveMode === 'finance' && activeCurrency && (
            <label className="class-explorer__currency">
              <span>Devise</span>
              <select value={activeCurrency} onChange={(event) => {
                setCurrency(event.target.value as Currency)
                setSelectedId(null)
                setExpanded(false)
              }}>
                {currencies.map((item) => <option key={item} value={item}>{item}</option>)}
              </select>
            </label>
          )}
        </div>
      </div>

      {rows.length === 0 ? (
        <p className="class-explorer__empty">
          {effectiveMode === 'students' ? 'Aucun effectif disponible pour l’année de référence.' : 'Aucun frais enregistré pour cette devise.'}
        </p>
      ) : (
        <div className="class-explorer__body">
          <div className="class-explorer__list">
            <p className="class-explorer__list-label">
              {effectiveMode === 'students' ? 'Classées par effectif' : 'Classées par solde restant'}
            </p>
            {(expanded ? rows : rows.slice(0, 6)).map((item) => (
              <button type="button" className="class-explorer__row" key={item.id}
                aria-pressed={selected?.id === item.id} onClick={() => setSelectedId(item.id)}>
                <span className="class-explorer__row-heading">
                  <strong>{item.name}</strong>
                  <span>{effectiveMode === 'students' ? item.students : `${Math.round(item.progress)} %`}</span>
                </span>
                <span className="class-explorer__track" aria-hidden="true">
                  <span style={{ width: `${item.progress}%` }} />
                </span>
              </button>
            ))}
            {rows.length > 6 && (
              <button className="class-explorer__more" type="button" onClick={() => setExpanded(!expanded)}>
                {expanded ? 'Réduire la liste' : `Voir les ${rows.length} groupes`}
              </button>
            )}
          </div>
          {selected && (
            <aside className="class-explorer__detail" aria-live="polite">
              <span className="class-explorer__detail-icon"><DashboardGlyph name="classes" /></span>
              <p className="class-explorer__detail-label">Classe sélectionnée</p>
              <h3>{selected.name}</h3>
              <dl>
                {effectiveMode === 'students' && (
                  <div><dt>Élèves actifs affectés</dt><dd>{selected.students}</dd></div>
                )}
                {effectiveMode === 'finance' && activeCurrency && (
                  <>
                    <div><dt>Attendu</dt><dd>{formatMoney(selected.expected, activeCurrency)}</dd></div>
                    <div><dt>Encaissé</dt><dd>{formatMoney(selected.paid, activeCurrency)}</dd></div>
                    <div><dt>Restant</dt><dd>{formatMoney(selected.remaining, activeCurrency)}</dd></div>
                  </>
                )}
                {effectiveMode === 'students' && financeAvailable && selectedFinance?.remaining.map((entry) => (
                  <div key={entry.currency}>
                    <dt>Solde restant · {entry.currency}</dt>
                    <dd>{formatMoney(String(entry.amount), entry.currency)}</dd>
                  </div>
                ))}
              </dl>
              {selected.id !== 'unassigned' && canAccess(role, 'classes') && (
                <Link to="/app/classes">Ouvrir les classes <DashboardGlyph name="arrow" /></Link>
              )}
            </aside>
          )}
        </div>
      )}
      {effectiveMode === 'finance' && (
        <p className="class-explorer__note">Les frais couvrent toutes les dates. Le regroupement utilise l’année de référence.</p>
      )}
    </section>
  )
}
