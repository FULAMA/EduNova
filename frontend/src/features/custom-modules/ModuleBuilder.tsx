import { useEffect, useState, type FormEvent } from 'react'
import { customModules, moduleFieldKey, notifyModulesChanged, type CatalogueItem, type CustomModule,
  type Definition, type FieldType, type ModuleField } from './customModuleApi'
import './customModules.css'

const blankField = (): ModuleField => ({ key: '', label: '', type: 'text', required: false, target: null })
const types: Array<[FieldType, string]> = [
  ['text', 'Texte'], ['number', 'Nombre'], ['date', 'Date'], ['boolean', 'Oui / non'], ['relation', 'Lien vers une fiche'],
]
const message = (reason: unknown) => reason instanceof Error ? reason.message : 'Une erreur est survenue.'

export function ModuleBuilder({ initialRequest = '', onCreated, onClose }: {
  initialRequest?: string; onCreated: (module: CustomModule) => void; onClose: () => void
}) {
  const [request, setRequest] = useState(initialRequest)
  const [draft, setDraft] = useState<Definition | null>(null)
  const [proposalSource, setProposalSource] = useState<'ai' | 'local'>('local')
  const [catalogue, setCatalogue] = useState<CatalogueItem[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let current = true
    void customModules.catalogue().then((r) => { if (current) setCatalogue(r.items) })
      .catch((e: unknown) => { if (current) setError(message(e)) })
    if (initialRequest.trim().length >= 3) {
      setBusy(true)
      void customModules.propose(initialRequest).then((r) => { if (current) { setDraft(r); setProposalSource(r.proposal_source ?? 'local') } })
        .catch((e: unknown) => { if (current) setError(message(e)) })
        .finally(() => { if (current) setBusy(false) })
    }
    return () => { current = false }
  }, [initialRequest])

  async function propose(event: FormEvent) {
    event.preventDefault()
    if (request.trim().length < 3) return
    setBusy(true); setError('')
    try { const proposal = await customModules.propose(request.trim()); setDraft(proposal); setProposalSource(proposal.proposal_source ?? 'local') }
    catch (e) { setError(message(e)) }
    finally { setBusy(false) }
  }

  function changeField(index: number, changes: Partial<ModuleField>) {
    setDraft((current) => current && ({ ...current,
      fields: current.fields.map((field, i) => i === index ? { ...field, ...changes } : field) }))
  }

  async function save(event: FormEvent) {
    event.preventDefault()
    if (!draft || busy) return
    const fields = draft.fields.map((field) => ({ ...field, label: field.label.trim(),
      key: moduleFieldKey(field.label), target: field.type === 'relation' ? field.target : null }))
    if (!draft.name.trim() || fields.some((f) => !f.label || (f.type === 'relation' && !f.target))) {
      setError('Renseignez le nom et tous les champs, y compris les sources des liens.'); return
    }
    if (new Set(fields.map((f) => f.key)).size !== fields.length) {
      setError('Les libellés des champs doivent être distincts.'); return
    }
    const related = [...new Set([...draft.related_modules,
      ...fields.filter((f) => f.type === 'relation' && f.target).map((f) => f.target!)])]
    setBusy(true); setError('')
    try {
      const created = await customModules.create({ name: draft.name, description: draft.description, fields, related_modules: related })
      notifyModulesChanged()
      onCreated(created)
    } catch (e) { setError(message(e)) }
    finally { setBusy(false) }
  }

  return <section className="custom-modules custom-modules__builder" aria-label="Créer un module personnalisé">
    <div className="custom-modules__heading"><div><h2>Créer un module</h2>
      <p>Décrivez votre besoin, puis vérifiez les champs et les liens proposés.</p></div>
      <button type="button" onClick={onClose}>Fermer</button></div>
    {error && <p className="custom-modules__error" role="alert">{error}</p>}
    {!draft ? <form onSubmit={(event) => void propose(event)}>
      <label>Décrivez le module souhaité
        <textarea value={request} onChange={(e) => setRequest(e.target.value)} maxLength={1500}
          placeholder="Ex. Créer un module de bibliothèque lié aux élèves" rows={3} required />
      </label>
      <button className="custom-modules__primary" disabled={busy || request.trim().length < 3}>
        {busy ? 'Préparation…' : 'Préparer la proposition'}</button>
    </form> : <form onSubmit={(event) => void save(event)}>
      <p role="status">{proposalSource === 'ai' ? 'Proposition du modèle IA' : 'Proposition locale'} · Vérifiez les champs avant activation.</p>
      <label>Nom du module<input value={draft.name} maxLength={100} required
        onChange={(e) => setDraft({ ...draft, name: e.target.value })} /></label>
      <label>Description<input value={draft.description} maxLength={500}
        onChange={(e) => setDraft({ ...draft, description: e.target.value })} /></label>
      <h3>Champs de la fiche</h3>
      {draft.fields.map((field, index) => <div className="custom-modules__field" key={index}>
        <label>Libellé<input value={field.label} maxLength={100} required
          onChange={(e) => changeField(index, { label: e.target.value })} /></label>
        <label>Type<select value={field.type} onChange={(e) => {
          const type = e.target.value as FieldType
          changeField(index, { type, target: type === 'relation' ? field.target : null })
        }}>{types.map(([id, label]) => <option value={id} key={id}>{label}</option>)}</select></label>
        {field.type === 'relation' && <label>Source<select value={field.target ?? ''} required
          onChange={(e) => changeField(index, { target: e.target.value || null })}>
          <option value="">Choisir une source</option>
          {catalogue.filter((c) => c.record_source).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select></label>}
        <label className="custom-modules__check"><input type="checkbox" checked={field.required}
          onChange={(e) => changeField(index, { required: e.target.checked })} /> Obligatoire</label>
        <button type="button" disabled={draft.fields.length === 1}
          onClick={() => setDraft({ ...draft, fields: draft.fields.filter((_, i) => i !== index) })}>Retirer</button>
      </div>)}
      <button type="button" disabled={draft.fields.length >= 24}
        onClick={() => setDraft({ ...draft, fields: [...draft.fields, blankField()] })}>Ajouter un champ</button>
      <h3>Modules associés</h3>
      <p>Les sources des champs liés seront associées automatiquement.</p>
      <div className="custom-modules__checks">{catalogue.map((item) =>
        <label className="custom-modules__check" key={item.id}><input type="checkbox"
          checked={draft.related_modules.includes(item.id)}
          onChange={(e) => setDraft({ ...draft, related_modules: e.target.checked
            ? [...draft.related_modules, item.id] : draft.related_modules.filter((id) => id !== item.id) })} />
          {item.name}</label>)}</div>
      <div className="custom-modules__actions">
        <button type="button" disabled={busy} onClick={() => { setDraft(null); setError('') }}>Revenir à la demande</button>
        <button className="custom-modules__primary" disabled={busy}>{busy ? 'Création…' : 'Créer et activer le module'}</button>
      </div>
    </form>}
  </section>
}
