import type { StudentStatus } from './types/student.types'

const statusLabels: Record<StudentStatus, string> = {
  active: 'Actif',
  inactive: 'Inactif',
  suspended: 'Suspendu',
  graduated: 'Diplômé',
  withdrawn: 'Retiré',
}

export function studentStatusLabel(status: StudentStatus): string {
  return statusLabels[status]
}

export function normalizeStudentSearch(value: string): string {
  return value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('fr').trim()
}
