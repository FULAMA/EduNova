// @vitest-environment jsdom
import { act, createElement } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { addTeacherDraftResult, getTeacherPeriods, getTeacherWorkList, type TeacherAssignment } from './teacher-portal.service'
import { TeacherClassWorkPanel } from './TeacherClassWorkPanel'

vi.mock('./teacher-portal.service', async (importOriginal) => ({
  ...await importOriginal<typeof import('./teacher-portal.service')>(),
  addTeacherDraftResult: vi.fn(),
  getTeacherPeriods: vi.fn(),
  getTeacherWorkList: vi.fn(),
}))

;(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const assignment: TeacherAssignment = {
  tenant_id: 't1', teacher_user_id: 'teacher', academic_class_id: 'class', academic_class_label: '6e Sciences',
  subject_id: 'biology', subject_label: 'Biologie', academic_year_id: 'year', academic_year_label: '2026-2027',
  assigned_by: 'admin', assigned_at: '2026-09-01T12:00:00Z',
}
let root: Root | undefined
let host: HTMLDivElement

async function flush() { await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)) }) }

beforeEach(() => {
  host = document.createElement('div')
  document.body.append(host)
  root = createRoot(host)
  vi.mocked(getTeacherPeriods).mockResolvedValue([{ id: 'period', name: 'Trimestre 1' }])
  vi.mocked(getTeacherWorkList).mockResolvedValue({
    academic_class_id: 'class', subject_id: 'biology', academic_period_id: 'period',
    class_label: '6e Sciences', subject_label: 'Biologie', period_label: 'Trimestre 1',
    items: [{ student_id: 's1', first_name: 'Amina', last_name: 'Kabila', has_record: true, record_status: 'DRAFT', record_version: 1 }],
  })
  vi.mocked(addTeacherDraftResult).mockResolvedValue({ average: 14, coefficient: 3 } as never)
})

afterEach(() => {
  act(() => root?.unmount())
  host.remove()
  root = undefined
  vi.clearAllMocks()
})

describe('TeacherClassWorkPanel', () => {
  it('loads only assigned class work and records a draft result', async () => {
    act(() => root?.render(createElement(TeacherClassWorkPanel, { assignment })))
    await act(async () => { host.querySelector('button')?.click() })
    await flush()

    expect(getTeacherPeriods).toHaveBeenCalledWith('year')
    expect(getTeacherWorkList).toHaveBeenCalledWith('class', 'biology', 'period')
    expect(host.textContent).toContain('Amina Kabila')

    const input = host.querySelector('input[name="average"]') as HTMLInputElement
    act(() => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(input, '14')
      input.dispatchEvent(new Event('input', { bubbles: true }))
    })
    const form = host.querySelector('form') as HTMLFormElement
    await act(async () => form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })))
    await flush()

    expect(addTeacherDraftResult).toHaveBeenCalledWith('class', 's1', 'period', 'biology', 14)
    expect(host.textContent).toContain('Elle reste à valider par l’établissement.')
  })
})
