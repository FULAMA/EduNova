import { apiRequest } from '../../shared/api/client'

export type AcademicClass = {
  id: string
  name: string
  active: boolean
}

export type AcademicOption = {
  id: string
  name: string
  code: string
  active: boolean
}

export type ClassOption = {
  id: string
  academic_class_id: string
  academic_option_id: string
  active: boolean
}

export type ClassSubject = {
  id: string
  academic_class_id: string
  subject_id: string
  coefficient: number
  academic_option_id: string | null
  active: boolean
}

export type AssignSubjectToClassInput = {
  subject_id: string
  coefficient: number
  academic_option_id?: string | null
}

export function listAcademicClasses(): Promise<AcademicClass[]> {
  return apiRequest('/classes', { authenticated: true })
}

export function createAcademicClass(name: string): Promise<AcademicClass> {
  return apiRequest('/classes', {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify({ name }),
  })
}

export function listAcademicOptions(): Promise<AcademicOption[]> {
  return apiRequest('/academic-catalogues/options', { authenticated: true })
}

export function createAcademicOption(name: string, code: string): Promise<AcademicOption> {
  return apiRequest('/academic-catalogues/options', {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify({ name, code }),
  })
}

export function listClassOptions(classId: string): Promise<ClassOption[]> {
  return apiRequest(`/classes/${encodeURIComponent(classId)}/options`, {
    authenticated: true,
  })
}

export function assignOptionToClass(classId: string, academicOptionId: string): Promise<ClassOption> {
  return apiRequest(`/classes/${encodeURIComponent(classId)}/options`, {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify({ academic_option_id: academicOptionId }),
  })
}

export function assignSubjectToClass(
  classId: string,
  payload: AssignSubjectToClassInput,
): Promise<ClassSubject> {
  return apiRequest<ClassSubject>(`/classes/${encodeURIComponent(classId)}/subjects`, {
    method: 'POST',
    authenticated: true,
    body: JSON.stringify(payload),
  })
}
