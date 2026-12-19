import { useRef, useState, type FormEvent } from 'react'
import { createStudent } from '../students/services/student.service'
import { describeStudentError } from '../students/student.errors'
import { StudentPersonalFields } from '../students/components/StudentPersonalFields'
import { personalDetailsDraft } from '../students/types/student-personal-details'

const fields = [
  { key: 'firstName', label: 'Prénom', required: true, type: 'text' },
  { key: 'lastName', label: 'Nom', required: true, type: 'text' },
  { key: 'email', label: 'Adresse e-mail', required: false, type: 'email' },
  { key: 'phone', label: 'Téléphone', required: false, type: 'tel' },
  { key: 'studentNumber', label: 'Matricule', required: false, type: 'text' },
] as const

type FieldKey = typeof fields[number]['key']
const emptyValues: Record<FieldKey, string> = {
  firstName: '', lastName: '', email: '', phone: '', studentNumber: '',
}

export function StudentCreationAssistant({ onClose }: { onClose: () => void }) {
  const [values, setValues] = useState(emptyValues)
  const [personalDetails, setPersonalDetails] = useState(personalDetailsDraft)
  const [step, setStep] = useState(0)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [createdName, setCreatedName] = useState('')
  const submitting = useRef(false)
  const field = fields[step]

  function next(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!field || (field.required && !values[field.key].trim())) return
    setError('')
    setStep((current) => current + 1)
  }

  async function submit() {
    if (submitting.current || !values.firstName.trim() || !values.lastName.trim()) return
    submitting.current = true
    setBusy(true)
    setError('')
    try {
      const student = await createStudent({
        firstName: values.firstName.trim(), lastName: values.lastName.trim(),
        email: values.email.trim() || undefined, phone: values.phone.trim() || undefined,
        studentNumber: values.studentNumber.trim() || undefined,
        ...(Object.values(personalDetails).some((value) => value.trim()) ? { personalDetails } : {}),
      })
      setCreatedName(student.firstName + ' ' + student.lastName)
    } catch (reason) {
      setError(describeStudentError(reason, 'La fiche ne peut pas être créée. Vérifiez les informations.'))
    } finally {
      submitting.current = false
      setBusy(false)
    }
  }

  return (
    <section className="student-assistant" aria-labelledby="student-assistant-title">
      <header>
        <h2 id="student-assistant-title">Créer une fiche élève</h2>
        <button type="button" onClick={onClose} disabled={busy}>{createdName ? 'Terminer' : 'Fermer'}</button>
      </header>
      {createdName ? (
        <p role="status">La fiche de {createdName} a été créée. <a href="/app/students">Voir les élèves</a></p>
      ) : field ? (
        <form onSubmit={next}>
          <p>Étape {step + 1} sur {fields.length} · {field.required ? 'Champ obligatoire' : 'Champ facultatif'}</p>
          <label>
            {field.label}
            <input autoFocus key={field.key} type={field.type} required={field.required}
              maxLength={field.key === 'email' ? 254 : 120}
              value={values[field.key]} onChange={(event) => setValues({ ...values, [field.key]: event.target.value })} />
          </label>
          <div className="student-assistant__actions">
            {step > 0 && <button type="button" onClick={() => setStep(step - 1)}>Retour</button>}
            {!field.required && <button type="button" onClick={() => {
              setValues({ ...values, [field.key]: '' })
              setStep(step + 1)
            }}>Ignorer</button>}
            <button type="submit">Suivant</button>
          </div>
        </form>
      ) : (
        <>
          <p>Vérifiez la fiche avant sa création dans l’établissement courant.</p>
          <dl>{fields.map((item, index) => (
            <div key={item.key}><dt>{item.label}</dt><dd>{values[item.key] || 'Non renseigné'}</dd>
              <button type="button" disabled={busy} onClick={() => setStep(index)}>Modifier</button>
            </div>
          ))}</dl>
          <details>
            <summary>Ajouter les informations complémentaires facultatives</summary>
            <StudentPersonalFields value={personalDetails} onChange={setPersonalDetails} prefix="assistant-student" />
          </details>
          <button type="button" onClick={() => void submit()} disabled={busy}>{busy ? 'Création…' : 'Confirmer la création'}</button>
        </>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  )
}
