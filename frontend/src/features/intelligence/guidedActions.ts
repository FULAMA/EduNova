import { canAccess, canCreateCharges, canManageFeeCatalog, type AppModule } from '../auth/permissions'
import { listStudents, createStudentAcademicRecord } from '../students/services/student.service'
import { issueOfficialSchoolDocument } from '../students/services/issued-school-documents.service'
import { createAcademicClass, createAcademicOption, listAcademicClasses, listAcademicOptions, assignOptionToClass, assignSubjectToClass } from '../classes/classes.service'
import { createSubject, createAcademicCalendar, createAcademicPeriod, listSubjects, listAcademicCalendars, listAcademicPeriods } from '../academic-catalogues/academic-catalogue.service'
import { createAcademicYear, createEnrollment, createStudentAssignment, listAcademicYears } from '../enrollments/enrollment.service'
import { recordAttendance, type AttendanceStatus } from '../attendance/attendance.service'
import { createCharge, createFeeType, recordPayment, getBillingSummary, listFeeTypes, assignFeeType, type Currency } from '../finance/finance.service'
import { isPayableCharge, remainingForCharge, isValidPaymentAmount } from '../finance/chargeBalance'
import { createTimetableSession, listTeacherAssignmentsByClass } from '../timetable/timetable.service'
import { submitMyHRLeave } from '../admin/staff-self.service'
import { listHRProfiles, createHRContract, createHRAssignment } from '../admin/staff-hr.service'
import { listAdminDocumentRequestQueue, decideSchoolDocumentRequest, createPortalDocumentRequest } from '../students/services/school-document-requests.service'
import { getParentChildren } from '../parents/parent-portal.service'
import { getMyStudentProfile } from '../students/services/student-portal.service'
import { getMyTeacherAssignments, getMyGradeEntryPeriods, getMyAssignedClassStudents, saveTeacherSubjectAverage } from '../teachers/teacher-portal.service'
import { createStudentSupportIntervention } from '../students/student-support.service'
import { listStaffDirectory } from '../admin/staff.service'
import { listSecretariatWorkItems, assignSecretariatRequest } from '../admin/secretariat.service'

export type Values = Record<string, string>
export type Choice = { value: string; label: string }
export type ActionField = {
  key: string; label: string; type?: 'text' | 'date' | 'time' | 'number' | 'email' | 'select'
  optional?: boolean; min?: number; max?: number; depends?: string[]
  choices?: Choice[]; load?: (values: Values) => Promise<Choice[]>
}
export type GuidedAction = {
  id: string; label: string; module: AppModule; group: string; terms: string[]
  allowed?: (role: string) => boolean; fields: ActionField[]
  run: (values: Values, requestId: string) => Promise<unknown>
}
const text = (key: string, label: string, optional = false): ActionField => ({ key, label, optional })
const date = (key: string, label: string, optional = false): ActionField => ({ key, label, type: 'date', optional })
const number = (key: string, label: string, min = 0, max?: number): ActionField => ({ key, label, type: 'number', min, max })
const select = (key: string, label: string, load: NonNullable<ActionField['load']>, depends: string[] = []): ActionField => ({ key, label, type: 'select', load, depends })
const fixed = (key: string, label: string, options: Array<[string, string]>): ActionField => ({
  key, label, type: 'select', choices: options.map(([value, label]) => ({ value, label })),
})
const students = select('student', 'Élève', async () => (await listStudents()).map(s => ({ value: s.id, label: s.firstName + ' ' + s.lastName })))
const classes = select('class', 'Classe', async () => (await listAcademicClasses()).filter(c => c.active).map(c => ({ value: c.id, label: c.name })))
const years = select('year', 'Année scolaire', async () => (await listAcademicYears()).filter(y => y.status !== 'CLOSED').map(y => ({ value: y.id, label: y.label })))
const periods = select('period', 'Période', async () => (await listAcademicPeriods()).map(p => ({ value: p.id, label: p.name })))
const subjects = select('subject', 'Matière', async () => (await listSubjects()).filter(s => s.active).map(s => ({ value: s.id, label: s.name })))
const profiles = select('profile', 'Membre du personnel', async () => (await listHRProfiles()).map(p => ({ value: p.id, label: p.first_name + ' ' + p.last_name })))
const currency = fixed('currency', 'Devise', [['USD', 'USD'], ['CDF', 'CDF']])
const admin = (role: string) => role === 'ADMIN'
const managers = (role: string) => role === 'ADMIN' || role === 'DIRECTION'

export const guidedActions: GuidedAction[] = [
  { id: 'assignment', label: 'Créer une affectation de classe', module: 'enrollments', group: 'Scolarité', terms: ['creer une affectation de classe'],
    fields: [students, years, classes],
    run: v => createStudentAssignment({ student_id: v.student, academic_year_id: v.year, academic_class_id: v.class }) },
  { id: 'academic-record', label: 'Créer un relevé académique', module: 'students', group: 'Scolarité', terms: ['creer un releve academique'],
    fields: [students, periods, number('credits', 'Crédits totaux', 0)],
    run: v => createStudentAcademicRecord(v.student, v.period, Number(v.credits)) },
  { id: 'official-document', label: 'Émettre un document scolaire', module: 'students', group: 'Secrétariat', terms: ['emettre un document scolaire', 'emettre un certificat'],
    fields: [students, fixed('type', 'Document', [['ENROLLMENT_CERTIFICATE', 'Attestation d’inscription'], ['SCHOOLING_CERTIFICATE', 'Certificat de scolarité']])],
    run: v => issueOfficialSchoolDocument(v.student, v.type as 'ENROLLMENT_CERTIFICATE' | 'SCHOOLING_CERTIFICATE') },
  { id: 'assign-fee', label: 'Attribuer un type de frais', module: 'finance', allowed: canManageFeeCatalog, group: 'Finances', terms: ['attribuer un type de frais'],
    fields: [students, select('fee', 'Type de frais publié', async () => (await listFeeTypes()).filter(f => f.status === 'PUBLISHED').map(f => ({ value: f.id, label: f.name + ' · ' + f.amount + ' ' + f.currency })))],
    run: v => assignFeeType(v.fee, v.student) },

  { id: 'class', label: 'Créer une classe', module: 'classes', group: 'Scolarité', terms: ['creer une classe', 'ajouter une classe'],
    fields: [text('name', 'Nom de la classe')], run: v => createAcademicClass(v.name) },
  { id: 'option', label: 'Créer une option', module: 'academic-catalogues', group: 'Scolarité', terms: ['creer une option', 'ajouter une option'],
    fields: [text('name', 'Nom de l’option'), text('code', 'Code')], run: v => createAcademicOption(v.name, v.code) },
  { id: 'subject', label: 'Créer une matière', module: 'academic-catalogues', group: 'Scolarité', terms: ['creer une matiere', 'ajouter une matiere'],
    fields: [text('name', 'Nom de la matière'), text('code', 'Code'), number('coefficient', 'Coefficient', 0.01)],
    run: v => createSubject({ name: v.name, code: v.code, coefficient: Number(v.coefficient) }) },
  { id: 'calendar', label: 'Créer un calendrier scolaire', module: 'academic-catalogues', group: 'Scolarité', terms: ['creer un calendrier'],
    fields: [text('name', 'Nom'), text('description', 'Description', true)], run: v => createAcademicCalendar({ name: v.name, description: v.description || null }) },
  { id: 'year', label: 'Créer une année scolaire', module: 'enrollments', group: 'Scolarité', terms: ['creer une annee scolaire'],
    fields: [text('name', 'Libellé'), date('start', 'Date de début'), date('end', 'Date de fin')],
    run: v => createAcademicYear({ label: v.name, start_date: v.start, end_date: v.end }) },
  { id: 'period', label: 'Créer une période scolaire', module: 'academic-catalogues', group: 'Scolarité', terms: ['creer une periode'],
    fields: [text('name', 'Nom'), years, select('calendar', 'Calendrier', async () => (await listAcademicCalendars()).map(c => ({ value: c.id, label: c.name }))), date('start', 'Début'), date('end', 'Fin')],
    run: v => createAcademicPeriod({ name: v.name, academic_year_id: v.year, academic_calendar_id: v.calendar, start_date: v.start, end_date: v.end }) },
  { id: 'class-option', label: 'Associer une option à une classe', module: 'classes', group: 'Scolarité', terms: ['associer une option'],
    fields: [classes, select('option', 'Option', async () => (await listAcademicOptions()).filter(o => o.active).map(o => ({ value: o.id, label: o.name })))],
    run: v => assignOptionToClass(v.class, v.option) },
  { id: 'class-subject', label: 'Associer une matière à une classe', module: 'classes', allowed: admin, group: 'Scolarité', terms: ['associer une matiere'],
    fields: [classes, subjects, number('coefficient', 'Coefficient', 0.01)],
    run: v => assignSubjectToClass(v.class, { subject_id: v.subject, coefficient: Number(v.coefficient) }) },
  { id: 'enrollment', label: 'Inscrire un élève', module: 'enrollments', group: 'Scolarité', terms: ['inscrire un eleve', 'creer une inscription'],
    fields: [students, years, classes, date('date', 'Date d’inscription', true)],
    run: v => createEnrollment({ student_id: v.student, academic_year_id: v.year, academic_class_id: v.class, enrollment_date: v.date || undefined }) },
  { id: 'attendance', label: 'Enregistrer une présence', module: 'attendance', group: 'Vie scolaire', terms: ['enregistrer une presence', 'noter une absence', 'enregistrer une absence'],
    fields: [students, classes, years, select('period', 'Période', async v => (await listAcademicPeriods()).filter(p => p.academic_year_id === v.year).map(p => ({ value: p.id, label: p.name })), ['year']), date('date', 'Date'), fixed('status', 'Statut', [['PRESENT', 'Présent'], ['ABSENT', 'Absent'], ['LATE', 'En retard']]), fixed('justified', 'Justifié', [['false', 'Non'], ['true', 'Oui']])],
    run: v => recordAttendance({ student_id: v.student, academic_class_id: v.class, academic_year_id: v.year, academic_period_id: v.period, attendance_date: v.date, status: v.status as AttendanceStatus, justified: v.justified === 'true' }) },
  { id: 'session', label: 'Créer une séance d’emploi du temps', module: 'timetable', allowed: managers, group: 'Vie scolaire', terms: ['creer une seance', 'planifier un cours'],
    fields: [classes, years, select('assignment', 'Enseignant et matière', async v => (await listTeacherAssignmentsByClass(v.class)).filter(a => a.academic_year_id === v.year).map(a => ({ value: a.teacher_user_id + '|' + a.subject_id, label: (a.subject_label ?? a.subject_id) + ' · ' + a.teacher_user_id })), ['class', 'year']),
      date('date', 'Date'), { key: 'start', label: 'Heure de début', type: 'time' }, { key: 'end', label: 'Heure de fin', type: 'time' }, text('room', 'Salle', true)],
    run: v => createTimetableSession({ academic_class_id: v.class, academic_year_id: v.year, teacher_user_id: v.assignment.split('|')[0], subject_id: v.assignment.split('|')[1], session_date: v.date, starts_at: v.start, ends_at: v.end, room: v.room || null }) },
  { id: 'charge', label: 'Créer des frais pour un élève', module: 'finance', allowed: canCreateCharges, group: 'Finances', terms: ['creer des frais', 'ajouter des frais'],
    fields: [students, text('description', 'Description'), number('amount', 'Montant', 0.01), currency, date('due', 'Échéance', true)],
    run: v => createCharge({ student_id: v.student, description: v.description, amount: v.amount, currency: v.currency as Currency, due_date: v.due || undefined }) },
  { id: 'fee', label: 'Créer un type de frais', module: 'finance', allowed: canManageFeeCatalog, group: 'Finances', terms: ['creer un type de frais'],
    fields: [text('name', 'Nom'), text('category', 'Catégorie'), number('amount', 'Montant', 0.01), currency, text('description', 'Description', true)],
    run: v => createFeeType({ name: v.name, category: v.category, amount: v.amount, currency: v.currency as Currency, description: v.description || undefined }) },
  { id: 'payment', label: 'Enregistrer un paiement reçu', module: 'finance', group: 'Finances', terms: ['enregistrer un paiement', 'consigner un paiement'],
    fields: [students, select('charge', 'Frais concernés', async v => {
      const summary = await getBillingSummary(v.student)
      return summary.charges.filter(isPayableCharge).flatMap(c => {
        const remaining = remainingForCharge(c, summary.payments)
        return isValidPaymentAmount('0.01', remaining) ? [{ value: c.id, label: c.description + ' · ' + remaining + ' ' + c.currency + ' restant' }] : []
      })
    }, ['student']),
      number('amount', 'Montant reçu', 0.01), currency],
    run: (v, requestId) => recordPayment({ charge_id: v.charge, amount: v.amount, currency: v.currency as Currency, idempotency_key: requestId }) },
  { id: 'leave', label: 'Demander un congé', module: 'hr-self', group: 'Ressources humaines', terms: ['demander un conge', 'demande de conge'],
    fields: [fixed('type', 'Type de congé', [['ANNUAL', 'Congé annuel'], ['SICK', 'Maladie'], ['MATERNITY', 'Maternité'], ['PATERNITY', 'Paternité'], ['FAMILY', 'Famille'], ['UNPAID', 'Sans solde'], ['OTHER', 'Autre']]),
      date('start', 'Début'), date('end', 'Fin'), text('reason', 'Motif', true)],
    run: v => submitMyHRLeave({ leave_type: v.type, start_date: v.start, end_date: v.end, reason: v.reason || undefined }) },
  { id: 'contract', label: 'Créer un contrat RH en brouillon', module: 'hr', group: 'Ressources humaines', terms: ['creer un contrat'],
    fields: [profiles, fixed('type', 'Type de contrat', [['PERMANENT', 'CDI'], ['FIXED_TERM', 'CDD'], ['PROBATION', 'Essai'], ['CONSULTANCY', 'Consultance'], ['INTERNSHIP', 'Stage'], ['VOLUNTEER', 'Bénévolat']]), date('start', 'Début'), date('end', 'Fin', true)],
    run: v => createHRContract(v.profile, { contract_type: v.type, start_date: v.start, end_date: v.end || null, status: 'DRAFT' }) },
  { id: 'hr-assignment', label: 'Affecter un membre du personnel', module: 'hr', group: 'Ressources humaines', terms: ['affecter un membre du personnel'],
    fields: [profiles, fixed('type', 'Type d’affectation', [['DEPARTMENT', 'Département'], ['POSITION', 'Fonction'], ['CLASS', 'Classe'], ['SUBJECT', 'Matière'], ['DUTY', 'Mission']]), text('label', 'Libellé'), date('start', 'Début')],
    run: v => createHRAssignment(v.profile, { assignment_type: v.type, label: v.label, start_date: v.start, status: 'ACTIVE' }) },
  { id: 'document-decision', label: 'Décider une demande de document', module: 'document-requests', group: 'Secrétariat', terms: ['traiter une demande de document'],
    fields: [select('request', 'Demande en attente', async () => (await listAdminDocumentRequestQueue({ status: 'PENDING', limit: 100 })).map(r => ({ value: r.id, label: r.student_first_name + ' ' + r.student_last_name + ' · ' + r.document_type }))),
      fixed('decision', 'Décision', [['APPROVED', 'Approuver'], ['REJECTED', 'Refuser']]), text('reason', 'Motif', true)],
    run: v => decideSchoolDocumentRequest(v.request, v.decision as 'APPROVED' | 'REJECTED', v.reason || undefined) },
  { id: 'secretariat-assignment', label: 'Affecter une demande au secrétariat', module: 'document-requests', group: 'Secrétariat', terms: ['affecter une demande'],
    fields: [select('request', 'Demande', async () => (await listSecretariatWorkItems()).filter(r => !r.assigned_to).map(r => ({ value: r.request_id, label: r.student_first_name + ' ' + r.student_last_name + ' · ' + r.document_type }))),
      select('staff', 'Destinataire', async () => (await listStaffDirectory({ limit: 100 })).map(s => ({ value: s.user_id, label: s.email }))), text('notes', 'Notes', true)],
    run: v => assignSecretariatRequest(v.request, { assigned_to: v.staff, notes: v.notes || undefined }) },
  { id: 'parent-document', label: 'Demander un document pour mon enfant', module: 'parent-portal', group: 'Espace parent', terms: ['demander un document pour mon enfant'],
    fields: [select('student', 'Enfant', async () => (await getParentChildren()).map(c => ({ value: c.student.id, label: c.student.first_name + ' ' + c.student.last_name }))),
      fixed('type', 'Document', [['ENROLLMENT_CERTIFICATE', 'Attestation d’inscription'], ['SCHOOLING_CERTIFICATE', 'Certificat de scolarité']]), text('purpose', 'Motif', true)],
    run: v => createPortalDocumentRequest('parent', v.student, v.type as 'ENROLLMENT_CERTIFICATE' | 'SCHOOLING_CERTIFICATE', v.purpose || undefined) },
  { id: 'student-document', label: 'Demander mon document scolaire', module: 'student-portal', group: 'Espace élève', terms: ['demander mon document'],
    fields: [select('student', 'Mon dossier', async () => { const p = await getMyStudentProfile(); return [{ value: p.student.id, label: p.student.first_name + ' ' + p.student.last_name }] }),
      fixed('type', 'Document', [['ENROLLMENT_CERTIFICATE', 'Attestation d’inscription'], ['SCHOOLING_CERTIFICATE', 'Certificat de scolarité']]), text('purpose', 'Motif', true)],
    run: v => createPortalDocumentRequest('student', v.student, v.type as 'ENROLLMENT_CERTIFICATE' | 'SCHOOLING_CERTIFICATE', v.purpose || undefined) },
  { id: 'grade', label: 'Saisir une moyenne de matière', module: 'teacher-portal', group: 'Espace enseignant', terms: ['saisir une moyenne', 'enregistrer une note'],
    fields: [select('assignment', 'Affectation', async () => (await getMyTeacherAssignments()).map((a, i) => ({ value: [a.academic_class_id, a.academic_year_id, a.subject_id].join('|'), label: (a.academic_class_label ?? 'Classe ' + (i + 1)) + ' · ' + (a.subject_label ?? 'Matière') + ' · ' + (a.academic_year_label ?? '') }))),
      select('period', 'Période', async v => { const [c, y, s] = v.assignment.split('|'); return (await getMyGradeEntryPeriods({ academic_class_id: c, academic_year_id: y, subject_id: s, teacher_user_id: '', tenant_id: '', assigned_by: '', assigned_at: '', academic_class_label: null, subject_label: null, academic_year_label: null })).map(p => ({ value: p.id, label: p.name })) }, ['assignment']),
      select('student', 'Élève', async v => { const [c, y] = v.assignment.split('|'); return (await getMyAssignedClassStudents(c, y)).map(s => ({ value: s.id, label: s.first_name + ' ' + s.last_name })) }, ['assignment']),
      number('average', 'Moyenne', 0)],
    run: v => saveTeacherSubjectAverage(v.student, v.period, v.assignment.split('|')[2], Number(v.average)) },
  { id: 'support', label: 'Planifier un suivi pédagogique', module: 'pedagogy-support', allowed: managers, group: 'Vie scolaire', terms: ['planifier un suivi pedagogique'],
    fields: [students, periods, select('teacher', 'Responsable', async () => (await listStaffDirectory({ role: 'PROF', limit: 100 })).map(s => ({ value: s.user_id, label: s.email }))),
      fixed('type', 'Type de suivi', [['ACADEMIC', 'Académique'], ['ATTENDANCE', 'Assiduité'], ['FAMILY_SUPPORT', 'Famille'], ['WELLBEING', 'Bien-être'], ['OTHER', 'Autre']]), fixed('priority', 'Priorité', [['LOW', 'Basse'], ['MEDIUM', 'Moyenne'], ['HIGH', 'Haute'], ['URGENT', 'Urgente']]), text('objective', 'Objectif'), text('plan', 'Actions séparées par des virgules'), date('date', 'Date de suivi')],
    run: v => createStudentSupportIntervention({ student_id: v.student, academic_period_id: v.period, assigned_to: v.teacher, intervention_type: v.type, priority: v.priority, objective: v.objective, action_plan: v.plan.split(',').map(s => s.trim()).filter(Boolean), follow_up_date: v.date }) },
]

export const moduleLinks: Array<{ module: AppModule; label: string; path: string }> = [
  { module: 'dashboard', label: 'Tableau de bord', path: '/app' },
  { module: 'students', label: 'Élèves', path: '/app/students' },
  { module: 'classes', label: 'Classes', path: '/app/classes' },
  { module: 'enrollments', label: 'Inscriptions', path: '/app/enrollments' },
  { module: 'academic-catalogues', label: 'Configuration scolaire', path: '/app/academic-catalogues' },
  { module: 'school-branding', label: 'Personnalisation de l’établissement', path: '/app/branding' },
  { module: 'attendance', label: 'Présences', path: '/app/attendance' },
  { module: 'timetable', label: 'Emploi du temps', path: '/app/timetable' },
  { module: 'finance', label: 'Finances', path: '/app/finance' },
  { module: 'finance-intelligence', label: 'Analyse financière', path: '/app/finance-intelligence' },
  { module: 'document-requests', label: 'Secrétariat', path: '/app/secretariat' },
  { module: 'secretariat-my-work', label: 'Mes tâches', path: '/app/my-work' },
  { module: 'staff', label: 'Personnel', path: '/app/staff' },
  { module: 'hr', label: 'Gestion RH', path: '/app/hr' },
  { module: 'hr-self', label: 'Mes congés', path: '/app/my-hr' },
  { module: 'pedagogy-support', label: 'Suivi pédagogique', path: '/app/pedagogy-support' },
  { module: 'parent-portal', label: 'Espace parent', path: '/app/parent-portal' },
  { module: 'student-portal', label: 'Espace élève', path: '/app/student-portal' },
  { module: 'teacher-portal', label: 'Espace enseignant', path: '/app/teacher-portal' },
  { module: 'direction-copilot', label: 'Copilote de direction', path: '/app/copilot' },
];

export function availableActions(role: string | undefined): GuidedAction[] {
  if (!role) return []
  return guidedActions.filter(a => canAccess(role, a.module) && (!a.allowed || a.allowed(role)))
}
export function normalizeActionText(value: string): string {
  return value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim()
}
export function matchGuidedAction(text: string, role: string | undefined): GuidedAction | undefined {
  const normalized = normalizeActionText(text)
  return availableActions(role).find(a => a.terms.some(term => normalized.includes(term)))
}
