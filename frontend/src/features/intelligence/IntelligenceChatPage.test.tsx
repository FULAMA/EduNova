// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiRequest } from '../../shared/api/client'
import IntelligenceChatPage from './IntelligenceChatPage'

vi.mock('../../shared/api/client', () => ({ apiRequest: vi.fn() }))

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const conversation = {
  id: 'conversation-1',
  title: 'Pilotage des inscriptions',
  status: 'OPEN',
  created_at: '2026-12-17T10:00:00Z',
  updated_at: '2026-12-17T10:00:00Z',
  messages: [],
}

let root: Root | undefined
let host: HTMLDivElement

async function flush() {
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)) })
}

async function renderPage() {
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
  await act(async () => {
    root?.render(createElement(IntelligenceChatPage))
  })
  await flush()
}

beforeEach(() => {
  vi.mocked(apiRequest).mockImplementation(async (path, options) => {
    if (path === '/api/v1/intelligence/conversations' && options?.method === 'POST') {
      return conversation as never
    }
    if (path === '/api/v1/intelligence/conversations') {
      return { items: [] } as never
    }
    if (path === `/api/v1/intelligence/conversations/${conversation.id}`) {
      return conversation as never
    }
    return {} as never
  })
})

afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  root = undefined
  vi.clearAllMocks()
})

describe('IntelligenceChatPage', () => {
  it('explains the current gateway capability and loads a private conversation list', async () => {
    await renderPage()
    expect(apiRequest).toHaveBeenCalledWith(
      '/api/v1/intelligence/conversations',
      { authenticated: true },
    )
    expect(host.textContent).toContain('Assistant de l’établissement')
    expect(host.textContent).toContain('Le traitement IA externe est désactivé')
    expect(host.textContent).not.toContain('Gateway sécurisé')
    expect(host.textContent).toContain('Mémoires personnelles')
    expect(apiRequest).toHaveBeenCalledWith('/api/v1/intelligence/memories', { authenticated: true })
    expect(host.textContent).toContain('Aucune conversation pour le moment.')
  })

  it('does not guess that external AI is enabled when its setting cannot be loaded', async () => {
    vi.mocked(apiRequest).mockImplementation(async (path) => {
      if (path === '/api/v1/intelligence/settings/external-ai-consent') throw new Error('settings unavailable')
      if (path === '/api/v1/intelligence/conversations') return { items: [] } as never
      return {} as never
    })

    await renderPage()
    expect(host.textContent).toContain('Le réglage de traitement IA est indisponible')
    expect(host.textContent).not.toContain('Le traitement IA externe est désactivé')
    expect([...host.querySelectorAll('button')].some((button) => button.textContent === 'Réessayer')).toBe(true)
  })

  it('reloads the external AI setting after an unavailable response', async () => {
    let settingsRequestCount = 0
    vi.mocked(apiRequest).mockImplementation(async (path) => {
      if (path === '/api/v1/intelligence/settings/external-ai-consent') {
        settingsRequestCount += 1
        if (settingsRequestCount === 1) throw new Error('settings unavailable')
        return { external_ai_consent: false, can_manage: true } as never
      }
      if (path === '/api/v1/intelligence/conversations') return { items: [] } as never
      return {} as never
    })

    await renderPage()
    const retry = [...host.querySelectorAll('button')].find((button) => button.textContent === 'Réessayer')
    await act(async () => { retry?.click(); await Promise.resolve() })

    expect(settingsRequestCount).toBe(2)
    expect(host.querySelector('.intelligence-chat__consent')?.textContent).toContain('Désactivé')
    const toggle = host.querySelector('.intelligence-chat__consent button') as HTMLButtonElement
    expect(toggle.textContent).toBe('Autoriser')
    expect(toggle.disabled).toBe(false)
  })

  it('creates a conversation when sending the first question', async () => {
    await renderPage()
    const input = host.querySelector<HTMLTextAreaElement>('[aria-label="Votre message"]')!
    const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value')!.set!
    await act(async () => {
      setter.call(input, 'Quel est le bilan des effectifs ?')
      input.dispatchEvent(new Event('input', { bubbles: true }))
    })
    await act(async () => { host.querySelector('form.intelligence-chat__start-form')?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })) })
    await flush()
    expect(apiRequest).toHaveBeenCalledWith('/api/v1/intelligence/conversations', expect.objectContaining({ method: 'POST' }))
    expect(apiRequest).toHaveBeenCalledWith('/api/v1/intelligence/conversations/conversation-1/messages', expect.objectContaining({ method: 'POST' }))
  })
  it('creates a conversation and opens its private workspace', async () => {
    await renderPage()
    const createButton = [...host.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Nouvelle conversation',
    )
    await act(async () => { createButton?.click() })
    await flush()

    expect(apiRequest).toHaveBeenCalledWith(
      '/api/v1/intelligence/conversations',
      expect.objectContaining({ method: 'POST', authenticated: true }),
    )
    expect(host.textContent).toContain('Votre espace de réflexion est prêt.')
    expect(host.textContent).toContain('Pilotage des inscriptions')
  })

  it('explains when browser speech recognition is unavailable', async () => {
    await renderPage()
    const createButton = [...host.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Nouvelle conversation',
    )
    await act(async () => { createButton?.click() })
    await flush()

    const dictateButton = [...host.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Dicter',
    )
    await act(async () => { dictateButton?.click() })
    expect(host.textContent).toContain('La dictée vocale n’est pas prise en charge')
  })


  it('allows only an authorized admin to toggle tenant AI consent', async () => {
    vi.mocked(apiRequest).mockImplementation(async (path, options) => {
      if (path === '/api/v1/intelligence/settings/external-ai-consent' && options?.method === 'PUT') {
        return { external_ai_consent: true } as never
      }
      if (path === '/api/v1/intelligence/settings/external-ai-consent') {
        return { external_ai_consent: false, can_manage: true } as never
      }
      if (path === '/api/v1/intelligence/conversations') return { items: [] } as never
      return {} as never
    })
    await renderPage()
    const authorize = [...host.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Autoriser',
    )
    expect(authorize).toBeTruthy()
    await act(async () => { authorize?.click() })
    expect(apiRequest).toHaveBeenCalledWith(
      '/api/v1/intelligence/settings/external-ai-consent',
      expect.objectContaining({ method: 'PUT', body: JSON.stringify({ enabled: true }) }),
    )
    expect(host.textContent).toContain('Traitement externe autorisé')
  })

})
