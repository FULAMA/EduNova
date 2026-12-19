// @vitest-environment jsdom
import { act, type ReactNode } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'

import type { DirectionDashboardData } from '../types/dashboard.types'
import { ClassSituationExplorer } from './ClassSituationExplorer'
import { DashboardAttention } from './DashboardAttention'
import { DashboardHeader } from './DashboardHeader/DashboardHeader'

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const data: DirectionDashboardData = {
  active_students: 8,
  academic_available: true,
  finance_available: true,
  academic_year_label: '2026–2027',
  headcount_by_class: [
    { class_id: 'a', class_name: 'Classe A', active_students: 4 },
    { class_id: 'b', class_name: 'Classe B', active_students: 3 },
  ],
  expected_amounts: [], paid_amounts: [], remaining_amounts: [], recovery_rates: [],
  financial_by_class: [
    {
      class_id: 'a', class_name: 'Classe A',
      expected: [{ currency: 'USD', amount: '100' }, { currency: 'CDF', amount: '1000' }],
      paid: [{ currency: 'USD', amount: '50' }, { currency: 'CDF', amount: '750' }],
      remaining: [{ currency: 'USD', amount: '50' }, { currency: 'CDF', amount: '250' }],
    },
    {
      class_id: 'b', class_name: 'Classe B',
      expected: [{ currency: 'USD', amount: '100' }],
      paid: [{ currency: 'USD', amount: '20' }],
      remaining: [{ currency: 'USD', amount: '80' }],
    },
  ],
  insights: {
    as_of_date: '2026-12-18', unassigned_students: 1, multiple_class_students: 1,
    overdue_charges: 2, overdue_amounts: [{ currency: 'USD', amount: '30' }],
    reference_year_status: 'DRAFT', reference_year_in_progress: true,
  },
}

let host: HTMLDivElement
let root: Root | undefined

function render(content: ReactNode) {
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
  act(() => root?.render(<MemoryRouter>{content}</MemoryRouter>))
}

afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  root = undefined
})

describe('Indicateurs et exploration', () => {
  it('présente les écarts et les montants provenant des données', () => {
    render(<DashboardAttention data={data} />)
    expect(host.textContent).toContain('1 élève sans classe')
    expect(host.textContent).toContain('dans plusieurs classes')
    expect(host.textContent).toContain('2 frais échus non réglés')
    expect(host.textContent).toContain('30,00')
    expect(host.textContent).toContain('Année de référence en brouillon')
  })

  it('signale les sources indisponibles sans inventer des écarts', () => {
    render(<DashboardAttention data={{ ...data, academic_available: false, finance_available: false, insights: null }} />)
    expect(host.textContent).toContain('Analyse partielle')
    expect(host.querySelectorAll('.dashboard-attention__item')).toHaveLength(0)
  })

  it('calcule la couverture à partir des effectifs fournis', () => {
    render(<DashboardHeader coverage={{ assigned: 6, total: 8 }} asOfDate="2026-12-18" />)
    expect(host.querySelector('[role="img"]')?.getAttribute('aria-label')).toContain('6 élèves affectés sur 8')
    expect(host.textContent).toContain('75')
    expect(host.textContent).toContain('18/12/2026')
  })

  it('change de classe et sépare les devises en vue financière', () => {
    render(<ClassSituationExplorer data={data} />)
    const rows = host.querySelectorAll<HTMLButtonElement>('.class-explorer__row')
    expect(rows).toHaveLength(2)
    act(() => rows[1].click())
    expect(host.querySelector('.class-explorer__detail h3')?.textContent).toBe('Classe B')
    const finance = [...host.querySelectorAll<HTMLButtonElement>('.class-explorer__tabs button')][1]
    act(() => finance.click())
    expect(host.querySelector('.class-explorer__detail h3')?.textContent).toBe('Classe B')
    expect(host.querySelector('.class-explorer__detail')?.textContent).toContain('80,00')
    const currency = host.querySelector<HTMLSelectElement>('select')!
    act(() => {
      currency.value = 'CDF'
      currency.dispatchEvent(new Event('change', { bubbles: true }))
    })
    expect(host.querySelectorAll('.class-explorer__row')).toHaveLength(1)
    expect(host.querySelector('.class-explorer__detail h3')?.textContent).toBe('Classe A')
    expect(host.querySelector('.class-explorer__detail')?.textContent).toContain('750,00')
  })
})
