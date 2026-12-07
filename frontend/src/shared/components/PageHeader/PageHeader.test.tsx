// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, describe, expect, it } from 'vitest'
import { PageHeader } from './PageHeader'

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true
let root: Root | undefined
let host: HTMLDivElement

afterEach(() => { act(() => root?.unmount()); host?.remove(); root = undefined })

describe('PageHeader', () => {
  it('provides a consistent semantic heading and context', () => {
    host = document.createElement('div'); document.body.append(host); root = createRoot(host)
    act(() => root?.render(createElement(PageHeader, { titleId: 'finance-title', eyebrow: 'Finance · Établissement', title: 'Paiements', description: 'Consultez les opérations.' })))
    expect(host.querySelector('h1#finance-title')?.textContent).toBe('Paiements')
    expect(host.querySelector('.page-header__eyebrow')?.textContent).toBe('Finance · Établissement')
    expect(host.querySelector('.page-header__description')?.textContent).toBe('Consultez les opérations.')
  })
})
