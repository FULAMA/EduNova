// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'

import { apiRequest } from '../../../shared/api/client'
import ActivateStudentPage from './ActivateStudentPage'

vi.mock('../../../shared/api/client', () => ({
  ApiError: class ApiError extends Error { status = 0 },
  apiRequest: vi.fn(),
}))

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true
let root: Root | undefined
let host: HTMLDivElement

afterEach(() => {
  act(() => root?.unmount())
  host?.remove()
  window.history.replaceState({}, '', '/')
  vi.resetAllMocks()
})

it('lets an invitee create an account without an existing session', async () => {
  window.history.replaceState({}, '', '/activate-student#token=student-invite-token-12345678901234567890')
  vi.mocked(apiRequest).mockResolvedValue({ status: 'ACTIVATED', student_id: 'student-1' } as never)
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
  await act(async () => root?.render(createElement(MemoryRouter, null, createElement(ActivateStudentPage))))

  const setInput = (id: string, value: string) => {
    const input = host.querySelector(`#${id}`) as HTMLInputElement
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set
    setter?.call(input, value)
    input.dispatchEvent(new Event('input', { bubbles: true }))
  }
  await act(async () => {
    setInput('student-activation-email', 'eleve@example.test')
    setInput('student-activation-password', 'mot-de-passe-eleve')
    setInput('student-activation-confirm-password', 'mot-de-passe-eleve')
  })
  const submit = host.querySelector('button[type="submit"]') as HTMLButtonElement
  await act(async () => { submit.click(); await Promise.resolve(); await Promise.resolve() })

  expect(apiRequest).toHaveBeenCalledWith('/student-account/activate', expect.objectContaining({
    method: 'POST',
    authenticated: false,
    body: JSON.stringify({
      token: 'student-invite-token-12345678901234567890',
      email: 'eleve@example.test',
      password: 'mot-de-passe-eleve',
    }),
  }))
  expect(host.textContent).toContain('Votre accès est prêt')
  expect(host.textContent).toContain('Votre compte est associé à votre dossier scolaire.')
  expect(host.textContent).toContain('Se connecter')
})
