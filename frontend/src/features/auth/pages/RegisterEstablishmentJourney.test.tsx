// @vitest-environment jsdom
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { registerEstablishment } from '../services/auth.service'
import LoginPage from './LoginPage'
import RegisterEstablishmentPage from './RegisterEstablishmentPage'

vi.mock('../services/auth.service', () => ({
  registerEstablishment: vi.fn(),
  login: vi.fn(),
  loginWithGoogle: vi.fn(),
  saveSession: vi.fn(),
}))
vi.mock('../components/GoogleLoginButton', () => ({ GoogleLoginButton: () => null }))

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const valid = {
  school_name: 'École des Lilas',
  admin_name: 'Marie Kabeya',
  email: 'marie@example.test',
  password: 'exemple123',
  confirm_password: 'exemple123',
}
const created = {
  tenant_id: '00000000-0000-0000-0000-000000000001',
  tenant_name: 'École des Lilas',
  tenant_slug: 'ecole-des-lilas',
  user_id: '00000000-0000-0000-0000-000000000002',
  admin_name: valid.admin_name,
  email: valid.email,
  role: 'ADMIN',
}
let host: HTMLDivElement
let root: Root

function input(name: string): HTMLInputElement {
  const field = host.querySelector<HTMLInputElement>(`input[name="${name}"]`)
  if (!field) throw new Error(`Champ absent : ${name}`)
  return field
}

function change(name: string, value: string) {
  const field = input(name)
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set?.call(field, value)
  field.dispatchEvent(new Event('input', { bubbles: true }))
  field.dispatchEvent(new Event('change', { bubbles: true }))
}

async function fill(overrides: Partial<typeof valid> = {}) {
  await act(async () => {
    for (const [name, value] of Object.entries({ ...valid, ...overrides })) change(name, value)
  })
}

async function submit() {
  await act(async () => {
    host.querySelector('form')?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
  })
}

beforeEach(() => {
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
  act(() => root.render(
    <MemoryRouter initialEntries={['/register']}>
      <Routes>
        <Route path="/register" element={<RegisterEstablishmentPage />} />
        <Route path="/login" element={<LoginPage />} />
      </Routes>
    </MemoryRouter>,
  ))
})

afterEach(() => {
  act(() => root.unmount())
  host.remove()
  vi.resetAllMocks()
})

describe('Parcours de création d’établissement', () => {
  it.each([
    ['school_name', '', 'requis'],
    ['school_name', 'A', 'au moins 2'],
    ['school_name', 'A'.repeat(201), 'dépasser 200'],
    ['admin_name', '', 'requis'],
    ['admin_name', 'A', 'au moins 2'],
    ['admin_name', 'A'.repeat(151), 'dépasser 150'],
    ['email', '', 'requise'],
    ['email', 'adresse-invalide', 'invalide'],
    ['password', '', 'requis'],
    ['password', 'court', 'au moins 8'],
    ['password', 'a'.repeat(129), 'dépasser 128'],
    ['confirm_password', '', 'requise'],
    ['confirm_password', 'différent123', 'correspondent'],
  ] as const)('affiche une erreur pour %s avec une valeur invalide', async (name, value, message) => {
    await fill({ [name]: value })
    await submit()
    const field = input(name)
    const errorId = field.getAttribute('aria-describedby')
    expect(field.getAttribute('aria-invalid')).toBe('true')
    expect(errorId).toBeTruthy()
    expect(document.getElementById(errorId!)?.textContent).toContain(message)
    expect(registerEstablishment).not.toHaveBeenCalled()
  })

  it('présente l’identifiant créé et prépare la connexion à cet établissement', async () => {
    vi.mocked(registerEstablishment).mockResolvedValue(created)
    await fill()
    await submit()
    expect(registerEstablishment).toHaveBeenCalledWith({
      school_name: valid.school_name, admin_name: valid.admin_name,
      email: valid.email, password: valid.password,
    })
    const confirmation = host.querySelector('.register-form__success')
    expect(confirmation?.textContent).toContain(created.tenant_name)
    expect(confirmation?.textContent).toContain(created.tenant_slug)
    const link = confirmation?.querySelector('a')
    expect(link?.getAttribute('href')).toBe('/login')
    await act(async () => { link?.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, button: 0 })) })
    expect(input('email').value).toBe(created.email)
    expect(input('tenant_identifier').value).toBe(created.tenant_slug)
    expect(input('password').value).toBe('')
  })

  it('conserve les saisies si la création échoue', async () => {
    vi.mocked(registerEstablishment).mockRejectedValue(new Error('indisponible'))
    await fill()
    await submit()
    expect(host.querySelector('[role="alert"]')?.textContent).toBeTruthy()
    expect(input('school_name').value).toBe(valid.school_name)
    expect(input('email').value).toBe(valid.email)
  })
})
