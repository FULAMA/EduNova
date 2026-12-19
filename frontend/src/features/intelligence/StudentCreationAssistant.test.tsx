// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot } from 'react-dom/client'
import { describe, expect, it, vi } from 'vitest'
import { createStudent } from '../students/services/student.service'
import { StudentCreationAssistant } from './StudentCreationAssistant'

vi.mock('../students/services/student.service', () => ({ createStudent: vi.fn() }))
;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

describe('StudentCreationAssistant', () => {
  it('collects required fields and creates only after confirmation', async () => {
    vi.mocked(createStudent).mockResolvedValue({ id: 'test', firstName: 'Marie', lastName: 'Test', status: 'active' })
    const host = document.createElement('div')
    document.body.append(host)
    const root = createRoot(host)
    act(() => root.render(createElement(StudentCreationAssistant, { onClose: vi.fn() })))
    const fill = (value: string) => {
      const input = host.querySelector('input')!
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!
      act(() => { setter.call(input, value); input.dispatchEvent(new Event('input', { bubbles: true })) })
    }
    const click = (label: string) => act(() => {
      Array.from(host.querySelectorAll('button')).find((button) => button.textContent === label)?.click()
    })
    fill('Marie')
    act(() => { host.querySelector('form')?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })) })
    fill('Test')
    act(() => { host.querySelector('form')?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })) })
    click('Ignorer')
    click('Ignorer')
    click('Ignorer')
    const postName = host.querySelector('#assistant-student-post_name') as HTMLInputElement
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!
    act(() => { setter.call(postName, 'Kasa'); postName.dispatchEvent(new Event('input', { bubbles: true })) })
    expect(createStudent).not.toHaveBeenCalled()
    await act(async () => { Array.from(host.querySelectorAll('button')).find((button) => button.textContent === 'Confirmer la création')?.click() })
    expect(createStudent).toHaveBeenCalledWith(expect.objectContaining({ firstName: 'Marie', lastName: 'Test', personalDetails: expect.objectContaining({ post_name: 'Kasa' }) }))
    expect(host.textContent).toContain('a été créée')
    act(() => root.unmount())
    host.remove()
  })
})
