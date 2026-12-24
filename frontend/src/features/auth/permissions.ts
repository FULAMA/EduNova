export type AppModule =
  | 'dashboard'
  | 'students'
  | 'classes'
  | 'enrollments'
  | 'admissions'
  | 'attendance'
  | 'finance'
  | 'academic-catalogues'
  | 'academic-results'
  | 'school-branding'
  | 'parent-portal'
  | 'student-portal'
  | 'teacher-portal'
  | 'timetable'
  | 'document-requests'
  | 'staff'
  | 'hr'
  | 'hr-self'
  | 'permissions'
  | 'direction-copilot'
  | 'intelligence-chat'
  | 'secretariat-my-work'
  | 'finance-intelligence'
  | 'pedagogy-support'
  | 'communications'
  | 'custom-modules'

const FINANCE_ROLES = ['ADMIN', 'DIRECTION', 'ACCOUNTANT', 'CASHIER'] as const
const STUDENT_DIRECTORY_ROLES = ['ADMIN', 'DIRECTION'] as const

// Miroir de require_role() côté backend. Le backend reste l'autorité :
// cette matrice sert uniquement à ne pas proposer des écrans voués au 403.
const MODULE_ROLES: Record<AppModule, readonly string[]> = {
  dashboard: ['ADMIN', 'DIRECTION', 'ACCOUNTANT', 'CASHIER', 'STUDENT'],
  students: STUDENT_DIRECTORY_ROLES,
  classes: ['ADMIN', 'DIRECTION'],
  enrollments: ['ADMIN', 'DIRECTION'],
  admissions: ['ADMIN', 'DIRECTION', 'SECRETARIAT'],
  attendance: ['ADMIN', 'DIRECTION'],
  'academic-catalogues': ['ADMIN'],
  'academic-results': ['ADMIN', 'DIRECTION'],
  'school-branding': ['ADMIN', 'DIRECTION'],
  'parent-portal': ['PARENT'],
  'student-portal': ['STUDENT'],
  'teacher-portal': ['PROF', 'TEACHER'],
  timetable: ['ADMIN', 'DIRECTION', 'PROF', 'TEACHER'],
  'document-requests': ['ADMIN', 'DIRECTION'],
  staff: ['ADMIN', 'DIRECTION'],
  hr: ['ADMIN', 'DIRECTION'],
  'hr-self': ['ADMIN', 'DIRECTION', 'PROF', 'TEACHER', 'ACCOUNTANT', 'CASHIER'],
  permissions: ['ADMIN', 'DIRECTION'],
  'direction-copilot': ['ADMIN', 'DIRECTION'],
  'intelligence-chat': ['ADMIN', 'DIRECTION', 'PROF', 'TEACHER', 'ACCOUNTANT', 'CASHIER', 'PARENT', 'STUDENT'],
  'secretariat-my-work': ['ADMIN', 'DIRECTION', 'PROF', 'TEACHER', 'ACCOUNTANT', 'CASHIER'],
  'finance-intelligence': ['ADMIN', 'DIRECTION', 'ACCOUNTANT'],
  'pedagogy-support': ['ADMIN', 'DIRECTION', 'PROF', 'TEACHER'],
  communications: ['ADMIN', 'DIRECTION'],
  'custom-modules': ['ADMIN', 'DIRECTION'],
  finance: FINANCE_ROLES,
}

export function canAccess(role: string | undefined, module: AppModule): boolean {
  return role !== undefined && MODULE_ROLES[module].includes(role)
}

const FEE_CATALOG_MANAGERS: readonly string[] = ['ADMIN', 'DIRECTION']

// Miroir de FINANCE_MANAGEMENT_ROLES (backend) : création, publication, archivage, attribution.
export function canManageFeeCatalog(role: string | undefined): boolean {
  return role !== undefined && FEE_CATALOG_MANAGERS.includes(role)
}

// Miroir de FINANCE_ENTRY_ROLES (backend) : création de charges, correction et annulation
// de paiements. CASHIER encaisse mais ne crée ni frais ni contre-écriture.
const FINANCE_ENTRY_MANAGERS: readonly string[] = ['ADMIN', 'DIRECTION', 'ACCOUNTANT']

export function canCreateCharges(role: string | undefined): boolean {
  return role !== undefined && FINANCE_ENTRY_MANAGERS.includes(role)
}

export function canCorrectPayments(role: string | undefined): boolean {
  return role !== undefined && FINANCE_ENTRY_MANAGERS.includes(role)
}

export function canManageStudents(role: string | undefined): boolean {
  return role !== undefined && STUDENT_DIRECTORY_ROLES.includes(role as never)
}

export function canManageClassSubjects(role: string | undefined): boolean {
  return role === 'ADMIN'
}
