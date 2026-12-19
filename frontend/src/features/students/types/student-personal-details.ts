export const personalDetailFields = [
  'post_name', 'birth_date', 'birth_place', 'address', 'father_name',
  'father_profession', 'mother_name', 'mother_profession', 'guardian_name',
  'family_medical_history',
] as const

export type PersonalDetailField = typeof personalDetailFields[number]
export type StudentPersonalDetails = Record<PersonalDetailField, string | null>
export type StudentPersonalDetailsDraft = Record<PersonalDetailField, string>

export function personalDetailsDraft(details?: Partial<StudentPersonalDetails>): StudentPersonalDetailsDraft {
  return Object.fromEntries(personalDetailFields.map((field) => [field, details?.[field] ?? ''])) as StudentPersonalDetailsDraft
}

export function personalDetailsPayload(details: Partial<StudentPersonalDetails>): Partial<StudentPersonalDetails> {
  return Object.fromEntries(personalDetailFields
    .filter((field) => details[field] !== undefined)
    .map((field) => [field, details[field]?.trim() || null])) as Partial<StudentPersonalDetails>
}
