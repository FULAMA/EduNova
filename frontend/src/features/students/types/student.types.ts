import type { StudentPersonalDetails } from './student-personal-details'

export type StudentStatus = 'active' | 'suspended' | 'graduated' | 'withdrawn' | 'inactive'

export type Student = {
  id: string
  firstName: string
  lastName: string
  email?: string | null
  phone?: string | null
  studentNumber?: string | null
  personalDetails?: StudentPersonalDetails
  status: StudentStatus
  className?: string
  potentialDuplicates?: Array<{
    id: string
    firstName: string
    lastName: string
    registrationNumber?: string | null
  }>
}
