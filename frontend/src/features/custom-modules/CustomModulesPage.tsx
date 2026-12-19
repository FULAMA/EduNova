import { useCallback, useContext, useEffect, useState, type FormEvent } from 'react'
import { CurrentUserContext } from '../auth/components/current-user.context'
import { ModuleActionAssistant } from '../intelligence/ModuleActionAssistant'
import { availableActions, type GuidedAction, type Values } from '../intelligence/guidedActions'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ModuleBuilder } from './ModuleBuilder'
import { LinkedModulePanel } from './LinkedModulePanel'
import { customModules, type CatalogueItem, type CustomModule, type ModuleField,
  type ModuleRecord, type RecordValue, type Reference } from './customModuleApi'
import './customModules.css'

const message = (e: unknown) => e instanceof Error ? e.message : 'Une erreur est survenue.'

export function CustomModulesPage() {
  const navigate = useNavigate()
  const [modules, setModules] = useState<CustomModule[]>([])
  const [builder, setBuilder] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  useEffect(() => {
    let current = true
    void customModules.list().then((r) => { if (current) setModules(r.items) })
      .catch((e: unknown) => { if (current) setError(message(e)) })
      .finally(() => { if (current) setLoading(false) })
    return () => { current = false }
  }, [])
  return <main className="custom-modules">
    <header className="custom-modules__heading"><div><h1>Modules personnalisés</h1>
      <p>Créez des espaces adaptés à votre établissement et reliez leurs fiches à EduNova.</p></div>
      {!builder && <button className="custom-modules__primary" onClick={() => setBuilder(true)}>Créer un module</button>}
    </header>
    {builder && <ModuleBuilder onClose={() => setBuilder(false)}
      onCreated={(m) => navigate('/app/custom-modules/' + m.id)} />}
    {error && <p className="custom-modules__error" role="alert">{error}</p>}
    {loading ? <p>Chargement…</p> : modules.length === 0 ? <p>Aucun module personnalisé pour cet établissement.</p> :
      <div className="custom-modules__grid">{modules.map((m) => <article className="custom-modules__card" key={m.id}>
        <h2>{m.name}</h2><p>{m.description || m.fields.length + ' champ(s)'}</p>
        <div className="custom-modules__links"><Link to={'/app/custom-modules/' + m.id}>Ouvrir le module</Link></div>
      </article>)}</div>}
  </main>
}

function ReferenceInput({ field, value, selectedLabel, onChange }: {
  field: ModuleField; value: string; selectedLabel?: string; onChange: (value: string) => void
}) {
  const [query, setQuery] = useState('')
  const [items, setItems] = useState<Reference[]>([])
  const [error, setError] = useState('')
  useEffect(() => {
    let current = true
    const timer = window.setTimeout(() => {
      if (!field.target) return
      void customModules.references(field.target, query).then((r) => {
        if (current) { setItems(r.items); setError('') }
      }).catch((e: unknown) => { if (current) setError(message(e)) })
    }, 200)
    return () => { current = false; window.clearTimeout(timer) }
  }, [field.target, query])
  const options = value && !items.some((item) => item.id === value)
    ? [{ id: value, label: selectedLabel ?? value }, ...items] : items
  return <div>
    <label>Rechercher · {field.label}<input value={query} onChange={(e) => setQuery(e.target.value)}
      placeholder="Rechercher une fiche" /></label>
    <label>{field.label}{field.required ? ' *' : ''}<select value={value} required={field.required}
      onChange={(e) => onChange(e.target.value)}>
      <option value="">Sélectionner une fiche</option>
      {options.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
    </select></label>
    {error && <small className="custom-modules__error" role="alert">{error}</small>}
  </div>
}

function RecordEditor({ module, record, onSave, onCancel }: {
  module: CustomModule; record?: ModuleRecord; onSave: (record: ModuleRecord) => void; onCancel: () => void
}) {
  const [values, setValues] = useState<Record<string, RecordValue>>(record?.values ?? {})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const change = (key: string, value: RecordValue) => setValues((current) => ({ ...current, [key]: value }))
  async function save(event: FormEvent) {
    event.preventDefault()
    setBusy(true); setError('')
    try { onSave(await customModules.save(module.id, values, record?.id)) }
    catch (e) { setError(message(e)) }
    finally { setBusy(false) }
  }
  return <section className="custom-modules__card"><h2>{record ? 'Modifier la fiche' : 'Nouvelle fiche'}</h2>
    <form onSubmit={(e) => void save(e)}>
      {module.fields.map((field) => field.type === 'relation' ?
        <ReferenceInput key={field.key} field={field} value={String(values[field.key] ?? '')}
          selectedLabel={record?.links.find((l) => l.field === field.key)?.label}
          onChange={(value) => change(field.key, value)} /> :
        field.type === 'boolean' ? <label className="custom-modules__check" key={field.key}>
          <input type="checkbox" checked={values[field.key] === true}
            onChange={(e) => change(field.key, e.target.checked)} /> {field.label}</label> :
        <label key={field.key}>{field.label}{field.required ? ' *' : ''}
          <input type={field.type === 'number' ? 'number' : field.type === 'date' ? 'date' : 'text'}
            step={field.type === 'number' ? 'any' : undefined} required={field.required}
            value={String(values[field.key] ?? '')} maxLength={field.type === 'text' ? 4000 : undefined}
            onChange={(e) => change(field.key, field.type === 'number' && e.target.value !== ''
              ? Number(e.target.value) : e.target.value)} />
        </label>)}
      {error && <p className="custom-modules__error" role="alert">{error}</p>}
      <div className="custom-modules__actions"><button type="button" onClick={onCancel}>Annuler</button>
        <button className="custom-modules__primary" disabled={busy}>{busy ? 'Enregistrement…' : 'Enregistrer'}</button></div>
    </form>
  </section>
}

export function CustomModulePage() {
  const user = useContext(CurrentUserContext)
  const [linkedAction, setLinkedAction] = useState<{ action: GuidedAction; values: Values; labels: Values } | null>(null)
  const { moduleId = '' } = useParams()
  const [params] = useSearchParams()
  const selected = params.get('record')
  const [expandedLinks, setExpandedLinks] = useState<string | null>(null)
  const [module, setModule] = useState<CustomModule | null>(null)
  const [records, setRecords] = useState<ModuleRecord[]>([])
  const [catalogue, setCatalogue] = useState<CatalogueItem[]>([])
  const [editing, setEditing] = useState<ModuleRecord | 'new' | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const load = useCallback(async () => {
    const [definition, rows, sources] = await Promise.all([
      customModules.get(moduleId), customModules.records(moduleId), customModules.catalogue(),
    ])
    return { definition, rows, sources }
  }, [moduleId])
  useEffect(() => {
    let current = true
    setLoading(true); setError(''); setModule(null); setEditing(null); setLinkedAction(null); setExpandedLinks(null)
    void load().then(({ definition, rows, sources }) => {
      if (current) { setModule(definition); setRecords(rows.items); setCatalogue(sources.items) }
    }).catch((e: unknown) => { if (current) setError(message(e)) })
      .finally(() => { if (current) setLoading(false) })
    return () => { current = false }
  }, [load])
  useEffect(() => {
    if (selected && records.some((record) => record.id === selected)) {
      document.getElementById('custom-record-' + selected)?.scrollIntoView?.({ block: 'nearest' })
      setExpandedLinks(selected)
    }
  }, [selected, records])
  function saved(record: ModuleRecord) {
    setRecords((current) => [record, ...current.filter((r) => r.id !== record.id)])
    setEditing(null)
  }
  function linkedActions(record: ModuleRecord): GuidedAction[] {
    const keys: Record<string, string> = {
      students: 'student', classes: 'class', staff: 'profile', subjects: 'subject', years: 'year',
    }
    const related = new Set(module?.related_modules ?? [])
    const aliases: Record<string, string> = {
      subjects: 'academic-catalogues', years: 'enrollments', catalogues: 'academic-catalogues',
      documents: 'document-requests', support: 'pedagogy-support', copilot: 'direction-copilot',
    }
    const modules = new Set([...related].map((id) => aliases[id] ?? id))
    return availableActions(user?.role).filter((action) => modules.has(action.module) &&
      action.fields.some((field) => field.type === 'select' &&
        record.links.some((link) => keys[link.target] === field.key)))
  }
  function openLinkedAction(record: ModuleRecord, action: GuidedAction) {
    const keys: Record<string, string> = {
      students: 'student', classes: 'class', staff: 'profile', subjects: 'subject', years: 'year',
    }
    const values: Values = {}
    const labels: Values = {}
    for (const field of action.fields) {
      if (field.type !== 'select') continue
      const link = record.links.find((item) => keys[item.target] === field.key)
      if (link) { values[field.key] = link.id; labels[field.key] = link.label }
    }
    setLinkedAction({ action, values, labels })
  }
  function display(record: ModuleRecord, field: ModuleField) {
    const value = record.values[field.key]
    if (value === null || value === undefined || value === '') return '—'
    if (field.type === 'boolean') return value ? 'Oui' : 'Non'
    return String(value)
  }
  if (loading) return <p>Chargement du module…</p>
  if (!module) return <p role="alert">{error || 'Module introuvable.'}</p>
  const related = module.related_modules.map((id) => catalogue.find((c) => c.id === id)).filter((c): c is CatalogueItem => !!c)
  return <main className="custom-modules">
    <p><Link to="/app/custom-modules">Tous les modules personnalisés</Link></p>
    <header className="custom-modules__heading"><div><h1>{module.name}</h1><p>{module.description}</p></div>
      {!editing && <button className="custom-modules__primary" onClick={() => setEditing('new')}>Ajouter une fiche</button>}</header>
    {related.length > 0 && <section className="custom-modules__card"><h2>Modules associés</h2>
      <div className="custom-modules__links">{related.map((c) => <Link key={c.id} to={c.path}>{c.name}</Link>)}</div></section>}
    {linkedAction && <ModuleActionAssistant role={user?.role} initialAction={linkedAction.action}
      initialValues={linkedAction.values} initialLabels={linkedAction.labels} onClose={() => setLinkedAction(null)} />}
    {editing && <RecordEditor key={editing === 'new' ? 'new' : editing.id} module={module}
      record={editing === 'new' ? undefined : editing} onSave={saved} onCancel={() => setEditing(null)} />}
    <section className="custom-modules__card"><h2>Fiches</h2>
      {records.length === 0 && <p>Aucune fiche pour le moment.</p>}
      {records.map((record) => <article className="custom-modules__record" id={'custom-record-' + record.id} key={record.id}
        aria-label={selected === record.id ? 'Fiche liée sélectionnée' : undefined}>
        {selected === record.id && <p>Fiche liée sélectionnée</p>}
        <dl>{module.fields.map((field) => {
          const link = record.links.find((l) => l.field === field.key)
          const source = link && catalogue.find((c) => c.id === link.target)
          const href = source && link ? source.id.startsWith('custom:') ? source.path + '?record=' + link.id
            : source.id === 'students' ? source.path + '/' + link.id : source.path : ''
          return <div style={{ display: 'contents' }} key={field.key}><dt>{field.label}</dt>
            <dd>{link && href ? <Link to={href}>{link.label}</Link> : display(record, field)}</dd></div>
        })}</dl>
        <div className="custom-modules__actions">
          <button onClick={() => setEditing(record)}>Modifier</button>
          <button onClick={() => setExpandedLinks(expandedLinks === record.id ? null : record.id)}>
            {expandedLinks === record.id ? 'Masquer les liens' : 'Voir les liens'}</button>
          {linkedActions(record).length > 0 && <details>
            <summary>Actions liées</summary>
            <div className="custom-modules__actions">{linkedActions(record).map((action) =>
              <button key={action.id} onClick={() => openLinkedAction(record, action)}>{action.label}</button>)}</div>
          </details>}
        </div>
        {expandedLinks === record.id && <LinkedModulePanel target={'custom:' + module.id} recordId={record.id} />}
      </article>)}
    </section>
  </main>
}
