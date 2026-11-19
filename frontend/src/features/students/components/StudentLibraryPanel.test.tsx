// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { searchStudentBooks } from '../services/student-library.service'
import StudentLibraryPanel from './StudentLibraryPanel'

vi.mock('../services/student-library.service', () => ({ searchStudentBooks: vi.fn() }))
;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

let root: Root | undefined
let host: HTMLDivElement
async function flush() { await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)) }) }

beforeEach(() => {
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
})

afterEach(() => {
  act(() => root?.unmount())
  host.remove()
  root = undefined
  vi.clearAllMocks()
})

describe('StudentLibraryPanel', () => {
  it('shows public catalogue results with attribution and source link', async () => {
    vi.mocked(searchStudentBooks).mockResolvedValue({ provider: 'Open Library', items: [{
      provider_id: 'OL1W', title: 'Mathématiques', authors: ['Auteur Test'], first_publish_year: 1900,
      cover_url: null, languages: ['fre'], has_fulltext: true, source_url: 'https://openlibrary.org/works/OL1W',
    }] })
    act(() => root?.render(createElement(StudentLibraryPanel)))
    const input = host.querySelector('input') as HTMLInputElement
    act(() => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(input, 'maths')
      input.dispatchEvent(new Event('input', { bubbles: true }))
    })
    const form = host.querySelector('form') as HTMLFormElement
    await act(async () => form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })))
    await flush()

    expect(searchStudentBooks).toHaveBeenCalledWith('maths')
    expect(host.textContent).toContain('Mathématiques')
    expect(host.textContent).toContain('Catalogue fourni par Open Library')
    expect((host.querySelector('a[href="https://openlibrary.org/works/OL1W"]') as HTMLAnchorElement).target).toBe('_blank')
  })
})
