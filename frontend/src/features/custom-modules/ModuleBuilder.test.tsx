// @vitest-environment jsdom
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ModuleBuilder } from './ModuleBuilder'
import { customModules, type Definition } from './customModuleApi'

vi.mock('./customModuleApi', async (original) => {
  const actual = await original<typeof import('./customModuleApi')>()
  return { ...actual, customModules: { catalogue: vi.fn(), propose: vi.fn(), create: vi.fn() },
    notifyModulesChanged: vi.fn() }
})
;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true
let root: Root | undefined
let host: HTMLDivElement | undefined

afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  vi.clearAllMocks()
})

describe('ModuleBuilder', () => {
  it('proposes a module and creates it after confirmation with its linked sources', async () => {
    const definition: Definition = { name: 'Transport', description: '', related_modules: ['finance'],
      fields: [{ key: 'trajet', label: 'Trajet', type: 'text', required: true, target: null },
        { key: 'eleve', label: 'Élève', type: 'relation', required: false, target: 'students' }] }
    vi.mocked(customModules.catalogue).mockResolvedValue({ items: [
      { id: 'students', name: 'Élèves', path: '/app/students', record_source: true },
      { id: 'finance', name: 'Finances', path: '/app/finance', record_source: false },
    ] })
    vi.mocked(customModules.propose).mockResolvedValue(definition)
    vi.mocked(customModules.create).mockResolvedValue({ ...definition, id: 'module-1', created_at: '' })
    const created = vi.fn()
    host = document.createElement('div')
    document.body.append(host)
    root = createRoot(host)
    await act(async () => { root?.render(<ModuleBuilder initialRequest="Créer un module de transport"
      onCreated={created} onClose={vi.fn()} />) })
    expect(customModules.create).not.toHaveBeenCalled()
    expect(host.textContent).toContain('Champs de la fiche')
    await act(async () => {
      host?.querySelector('form')?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
    })
    expect(customModules.create).toHaveBeenCalledWith(expect.objectContaining({
      related_modules: expect.arrayContaining(['finance', 'students']),
    }))
    expect(created).toHaveBeenCalledOnce()
  })
})
