import type { ChangeEvent } from 'react'
import type { PersonalDetailField, StudentPersonalDetails, StudentPersonalDetailsDraft } from '../types/student-personal-details'
import './StudentPersonalFields.css'

type Field = {
  name: PersonalDetailField
  label: string
  maxLength?: number
  type?: 'date' | 'textarea'
}

const groups: Array<{ title: string; fields: Field[] }> = [
  { title: 'Identité et coordonnées', fields: [
    { name: 'post_name', label: 'Postnom', maxLength: 100 },
    { name: 'birth_date', label: 'Date de naissance', type: 'date' },
    { name: 'birth_place', label: 'Lieu de naissance', maxLength: 150 },
    { name: 'address', label: 'Adresse de résidence', maxLength: 300 },
  ] },
  { title: 'Famille et tuteur', fields: [
    { name: 'father_name', label: 'Nom du père', maxLength: 160 },
    { name: 'father_profession', label: 'Profession du père', maxLength: 120 },
    { name: 'mother_name', label: 'Nom de la mère', maxLength: 160 },
    { name: 'mother_profession', label: 'Profession de la mère', maxLength: 120 },
    { name: 'guardian_name', label: 'Nom du tuteur déclaré', maxLength: 160 },
  ] },
  { title: 'Suivi familial facultatif', fields: [
    { name: 'family_medical_history', label: 'Antécédents médicaux familiaux utiles au suivi', type: 'textarea', maxLength: 1000 },
  ] },
]

export function StudentPersonalFields({ value, onChange, prefix }: {
  value: StudentPersonalDetailsDraft
  onChange: (value: StudentPersonalDetailsDraft) => void
  prefix: string
}) {
  return groups.map((group) => (
    <fieldset className="student-personal-fields" key={group.title}>
      <legend>{group.title}</legend>
      {group.fields.map((field) => {
        const id = prefix + '-' + field.name
        const common = {
          id, value: value[field.name], maxLength: field.maxLength,
          onChange: (event: ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
            onChange({ ...value, [field.name]: event.target.value }),
        }
        return <label key={field.name} htmlFor={id} className={field.type === 'textarea' ? 'student-personal-fields__wide' : undefined}>
          {field.label} <small>Facultatif</small>
          {field.type === 'textarea'
            ? <textarea {...common} rows={3} placeholder="Indiquer uniquement les éléments utiles au suivi de l’élève." />
            : <input {...common} type={field.type ?? 'text'} />}
        </label>
      })}
      {group.title === 'Famille et tuteur' && <p>Les coordonnées et autorisations des responsables se gèrent dans la rubrique « Responsables légaux et contacts » du dossier.</p>}
    </fieldset>
  ))
}

export function StudentPersonalDetailsView({ details }: { details?: Partial<StudentPersonalDetails> }) {
  return groups.map((group) => (
    <section className="student-personal-view" key={group.title}>
      <h3>{group.title}</h3>
      <dl>
        {group.fields.map((field) => {
          const raw = details?.[field.name]
          const display = field.name === 'birth_date' && raw
            ? raw.split('-').reverse().join('/') : raw
          return <div key={field.name}><dt>{field.label}</dt><dd>{display || 'Non renseigné'}</dd></div>
        })}
      </dl>
    </section>
  ))
}
