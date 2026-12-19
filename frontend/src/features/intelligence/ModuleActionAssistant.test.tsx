// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot } from 'react-dom/client'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as classes from '../classes/classes.service'
import { availableActions, matchGuidedAction } from './guidedActions'
import { ModuleActionAssistant } from './ModuleActionAssistant'

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true
afterEach(() => vi.restoreAllMocks())

describe('guided module actions', () => {
  it('matches French requests with or without accents', () => {
    expect(matchGuidedAction('Aide-moi à créer une classe', 'ADMIN')?.id).toBe('class')
    expect(matchGuidedAction('demander un conge', 'PROF')?.id).toBe('leave')
  })
  it('only lists actions available to the current role', () => {
    expect(availableActions('PARENT').map(a => a.id)).toEqual(['parent-document'])
    expect(availableActions('STUDENT').map(a => a.id)).toEqual(['student-document'])
    expect(availableActions(undefined)).toEqual([])
    expect(matchGuidedAction('creer une classe', 'PARENT')).toBeUndefined()
  })
  it('requires confirmation before creating a class', async () => {
    const create = vi.spyOn(classes, 'createAcademicClass').mockResolvedValue({ id: 'test', name: '6e A', active: true })
    const host = document.createElement('div')
    document.body.append(host)
    const root = createRoot(host)
    act(() => root.render(createElement(ModuleActionAssistant, {
      role: 'ADMIN', initialAction: matchGuidedAction('creer une classe', 'ADMIN'), onClose: vi.fn(),
    })))
    const input = host.querySelector('input')!
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!
    act(() => { setter.call(input, '6e A'); input.dispatchEvent(new Event('input', { bubbles: true })) })
    act(() => { host.querySelector('form')!.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })) })
    expect(create).not.toHaveBeenCalled()
    await act(async () => {
      Array.from(host.querySelectorAll('button')).find(b => b.textContent === 'Confirmer l’action')?.click()
    })
    expect(create).toHaveBeenCalledWith('6e A')
    expect(host.textContent).toContain('Action effectuée')
    act(() => root.unmount())
    host.remove()
  })
})
