import { describe, expect, it } from 'vitest'
import { getGuideForPath, getVisibleGuides } from './guide-content'
describe('EduNova guide content', () => {
 it('only proposes guides relevant to the signed-in role', () => {
  const ids = getVisibleGuides('CASHIER').map((guide)=>guide.id)
  expect(ids).toContain('finance')
  expect(ids).not.toContain('students')
  expect(ids).not.toContain('permissions')
 })
 it('provides parent and student guidance without administrative guides', () => {
  expect(getVisibleGuides('PARENT').map((guide)=>guide.id)).toEqual(['parent'])
  expect(getVisibleGuides('STUDENT').map((guide)=>guide.id)).toEqual(['dashboard','student'])
 })
 it('finds contextual help for the current screen', () => {
  expect(getGuideForPath('/app/students/123','ADMIN')?.id).toBe('students')
  expect(getGuideForPath('/app/finance','ACCOUNTANT')?.id).toBe('finance')
 })
 it('does not offer help for a module outside the role perimeter', () => {
  expect(getGuideForPath('/app/students','CASHIER')).toBeUndefined()
 })
})
