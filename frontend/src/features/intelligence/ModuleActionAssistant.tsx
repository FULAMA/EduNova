import { useEffect, useRef, useState, type FormEvent } from 'react'
import { availableActions, moduleLinks, normalizeActionText, type ActionField, type Choice, type GuidedAction, type Values } from './guidedActions'
import { canAccess } from '../auth/permissions'

function FieldEditor({ field, values, value, onChange }: {
  field: ActionField; values: Values; value: string; onChange: (value: string, label?: string) => void
}) {
  const [choices, setChoices] = useState<Choice[]>(field.choices ?? [])
  const [loading, setLoading] = useState(Boolean(field.load))
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const initialValues = useRef(values)
  useEffect(() => {
    if (!field.load) return
    let active = true
    setLoading(true)
    setError('')
    void field.load(initialValues.current).then(result => {
      if (active) setChoices(result)
    }).catch(() => {
      if (active) setError('Impossible de charger les choix disponibles.')
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [field, attempt])
  return (
    <>
      <label>
        {field.label}
        {field.type === 'select' ? (
          <select required={!field.optional} value={value} disabled={loading || Boolean(error)}
            onChange={event => onChange(event.target.value, choices.find(c => c.value === event.target.value)?.label)}>
            <option value="">{loading ? 'Chargement…' : 'Sélectionner'}</option>
            {choices.map(c => <option key={c.value} value={c.value}>{c.label}</option>)}
          </select>
        ) : (
          <input autoFocus required={!field.optional} type={field.type ?? 'text'} value={value}
            min={field.min} max={field.max} step={field.type === 'number' ? 'any' : undefined}
            maxLength={field.type === 'text' || !field.type ? 250 : undefined}
            onChange={event => onChange(event.target.value)} />
        )}
      </label>
      {error && <p role="alert">{error} <button type="button" onClick={() => setAttempt(n => n + 1)}>Réessayer</button></p>}
      {field.type === 'select' && !loading && !error && !choices.length && <p role="status">Aucun choix disponible. Vérifiez les données du module concerné.</p>}
    </>
  )
}

function ActionForm({ action, onClose, initialValues = {}, initialLabels = {} }: {
  action: GuidedAction; onClose: () => void; initialValues?: Values; initialLabels?: Values
}) {
  const [values, setValues] = useState<Values>(initialValues)
  const [labels, setLabels] = useState<Values>(initialLabels)
  const [step, setStep] = useState(() => {
    const missing = action.fields.findIndex((f) => !f.optional && !initialValues[f.key])
    return missing < 0 ? action.fields.length : missing
  })
  const [editing, setEditing] = useState(false)
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState(false)
  const [error, setError] = useState('')
  const submitting = useRef(false)
  const requestId = useRef(crypto.randomUUID())
  const field = action.fields[step]

  function change(value: string, label?: string) {
    if (!field) return
    const next = { ...values, [field.key]: value }
    const nextLabels = { ...labels, [field.key]: label ?? value }
    for (const dependent of action.fields) {
      if (dependent.depends?.includes(field.key) && value !== values[field.key]) {
        delete next[dependent.key]
        delete nextLabels[dependent.key]
      }
    }
    setValues(next)
    setLabels(nextLabels)
    setError('')
  }

  function next(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!field || (!field.optional && !values[field.key]?.trim())) return
    setError('')
    if (editing) {
      setEditing(false)
      const missing = action.fields.findIndex(f => !f.optional && !values[f.key]?.trim())
      setStep(missing < 0 ? action.fields.length : missing)
    } else setStep(step + 1)
  }

  async function confirm() {
    if (submitting.current) return
    if (action.fields.some(f => !f.optional && !values[f.key]?.trim())) return
    const start = values.start || ''
    const end = values.end || ''
    if (start && end && end < start) {
      setError('La fin doit être postérieure ou égale au début.')
      return
    }
    submitting.current = true
    setBusy(true)
    setError('')
    try {
      await action.run(values, requestId.current)
      setDone(true)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'L’action n’a pas pu être finalisée. Vérifiez le module avant de réessayer.')
    } finally {
      submitting.current = false
      setBusy(false)
    }
  }

  return (
    <section className="student-assistant" aria-label={action.label}>
      <header><h2>{action.label}</h2><button type="button" disabled={busy} onClick={onClose}>{done ? 'Terminer' : 'Fermer'}</button></header>
      {done ? <p role="status">Action effectuée dans l’établissement courant.</p> : field ? (
        <form onSubmit={next}>
          <p>Étape {step + 1} sur {action.fields.length} · {field.optional ? 'Facultatif' : 'Obligatoire'}</p>
          <FieldEditor key={field.key + ':' + JSON.stringify(field.depends?.map(k => values[k]) ?? [])}
            field={field} values={values} value={values[field.key] ?? ''} onChange={change} />
          <div className="student-assistant__actions">
            {step > 0 && <button type="button" onClick={() => { setEditing(false); setStep(step - 1) }}>Retour</button>}
            {field.optional && <button type="button" onClick={() => {
              change('')
              setEditing(false)
              setStep(editing ? action.fields.length : step + 1)
            }}>Ignorer</button>}
            <button type="submit">{editing ? 'Revenir au récapitulatif' : 'Suivant'}</button>
          </div>
        </form>
      ) : (
        <>
          <p>Vérifiez les informations avant de confirmer.</p>
          <dl>{action.fields.map((f, i) => <div key={f.key}><dt>{f.label}</dt><dd>{labels[f.key] || values[f.key] || 'Non renseigné'}</dd>
            <button type="button" disabled={busy} onClick={() => { setEditing(true); setStep(i) }}>Modifier</button></div>)}</dl>
          <button type="button" disabled={busy} onClick={() => void confirm()}>{busy ? 'En cours…' : 'Confirmer l’action'}</button>
        </>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  )
}

export function ModuleActionAssistant({ role, initialAction, initialValues, initialLabels, onClose }: {
  role?: string; initialAction?: GuidedAction; initialValues?: Values; initialLabels?: Values; onClose: () => void
}) {
  const [selected, setSelected] = useState<GuidedAction | undefined>(initialAction)
  const [search, setSearch] = useState('')
  if (selected) return <ActionForm key={selected.id} action={selected} onClose={onClose}
    initialValues={initialValues} initialLabels={initialLabels} />
  const actions = availableActions(role).filter(a => normalizeActionText(a.group + ' ' + a.label).includes(normalizeActionText(search)))
  return (
    <section className="student-assistant" aria-label="Actions guidées">
      <header><h2>Actions guidées</h2><button type="button" onClick={onClose}>Fermer</button></header>
      <label>Rechercher une action<input type="search" value={search} onChange={e => setSearch(e.target.value)} /></label>
      {actions.length === 0 && <p role="status">Aucune action disponible pour cette recherche.</p>}
      {Array.from(new Set(actions.map(a => a.group))).map(group => (
        <div key={group}><h3>{group}</h3><div className="student-assistant__actions">
          {actions.filter(a => a.group === group).map(a => <button type="button" key={a.id} onClick={() => setSelected(a)}>{a.label}</button>)}
        </div></div>
      ))}
      <details><summary>Consulter les modules disponibles</summary>
        <div className="student-assistant__actions">{moduleLinks.filter(m => canAccess(role, m.module)).map(m => <a key={m.path} href={m.path}>{m.label}</a>)}</div>
      </details>
    </section>
  )
}
