import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'

import { ApiError } from '../../shared/api/client'
import { listAcademicYears } from '../enrollments/enrollment.service'
import { listAcademicStructures, type AcademicStructure } from './academic-structure.service'
import {
  activateAcademicPolicy, archiveAcademicPolicy, createAcademicPolicy, listAcademicPolicies,
  updateAcademicPolicy, type AcademicPolicy, type AcademicPolicyScope, type AcademicEvaluationMode,
} from './academic-policy.service'

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 409) return 'Une politique est déjà active sur ce périmètre. Archivez-la avant d’activer la nouvelle version.'
    return error.message
  }
  return 'Impossible de charger ou modifier les politiques académiques. Réessayez.'
}

export function AcademicPolicySection() {
  const [policies, setPolicies] = useState<AcademicPolicy[]>([])
  const [years, setYears] = useState<{ id: string; label: string; status: string }[]>([])
  const [structures, setStructures] = useState<AcademicStructure[]>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [editingPolicyId, setEditingPolicyId] = useState<string | null>(null)
  const [name, setName] = useState('Politique générale')
  const [scope, setScope] = useState<AcademicPolicyScope>('SCHOOL')
  const [scopeId, setScopeId] = useState('')
  const [mode, setMode] = useState<AcademicEvaluationMode>('NUMERIC')
  const [scale, setScale] = useState('20')
  const [passing, setPassing] = useState('10')
  const [minimum, setMinimum] = useState('8')
  const [maxFailed, setMaxFailed] = useState('2')
  const [precision, setPrecision] = useState('2')
  const [levels, setLevels] = useState('Non acquis\nEn cours d’acquisition\nAcquis\nDépassé')
  const [effectiveFrom, setEffectiveFrom] = useState('')
  const [effectiveTo, setEffectiveTo] = useState('')

  const load = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const [nextPolicies, nextYears, nextStructures] = await Promise.all([
        listAcademicPolicies(), listAcademicYears(), listAcademicStructures(),
      ])
      setPolicies(nextPolicies)
      setYears(nextYears)
      setStructures(nextStructures)
    } catch (reason) { setError(errorMessage(reason)) }
    finally { setLoading(false) }
  }, [])

  useEffect(() => { void Promise.resolve().then(load) }, [load])

  const activeStructure = structures.find((item) => item.status === 'ACTIVE')
  const gradeOptions = useMemo(() => activeStructure?.nodes.filter((node) => node.node_type === 'GRADE') ?? [], [activeStructure])
  const scopeOptions = scope === 'GRADE'
    ? gradeOptions.map((item) => ({ id: item.id, label: item.name }))
    : years.map((item) => ({ id: item.id, label: item.label }))
  const scopeKey = (policy: AcademicPolicy) => `${policy.scope_type}:${policy.scope_id ?? 'ROOT'}`

  function resetForm() {
    setEditingPolicyId(null)
    setName('Nouvelle politique')
    setScope('SCHOOL'); setScopeId(''); setMode('NUMERIC')
    setScale('20'); setPassing('10'); setMinimum('8'); setMaxFailed('2'); setPrecision('2')
    setLevels('Non acquis\nEn cours d’acquisition\nAcquis\nDépassé')
    setEffectiveFrom(''); setEffectiveTo('')
  }

  function editDraft(policy: AcademicPolicy) {
    if (policy.status !== 'DRAFT') return
    setEditingPolicyId(policy.id)
    setName(policy.name)
    setScope(policy.scope_type)
    setScopeId(policy.scope_id ?? '')
    setMode(policy.evaluation_mode)
    setScale(String(policy.grading_scale ?? 20))
    setPassing(String(policy.passing_average ?? 10))
    setMinimum(String(policy.minimum_subject_average ?? 8))
    setMaxFailed(String(policy.max_failed_subjects ?? 2))
    setPrecision(String(policy.rounding_precision))
    setLevels(policy.competency_levels.join('\n'))
    setEffectiveFrom(policy.effective_from ?? '')
    setEffectiveTo(policy.effective_to ?? '')
    setNotice(`Modification du brouillon v${policy.version}. Son périmètre reste verrouillé.`)
    setError('')
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(''); setNotice('')
    try {
      const numeric = mode !== 'COMPETENCY'
      const payload = {
        name: name.trim(), scope_type: scope, scope_id: scope === 'SCHOOL' ? null : scopeId,
        evaluation_mode: mode, grading_scale: numeric ? Number(scale) : null,
        passing_average: numeric ? Number(passing) : null,
        minimum_subject_average: numeric ? Number(minimum) : null,
        max_failed_subjects: numeric ? Number(maxFailed) : null,
        rounding_precision: Number(precision),
        competency_levels: mode === 'NUMERIC' ? [] : levels.split('\n').map((value) => value.trim()).filter(Boolean),
        effective_from: effectiveFrom || null, effective_to: effectiveTo || null,
      }
      if (editingPolicyId) {
        const updated = await updateAcademicPolicy(editingPolicyId, payload)
        setNotice(`Brouillon v${updated.version} mis à jour. Vérifiez-le avant activation.`)
      } else {
        const created = await createAcademicPolicy(payload)
        setNotice(`Brouillon v${created.version} créé. Activez-le après avoir vérifié le périmètre.`)
      }
      resetForm(); await load()
    } catch (reason) { setError(errorMessage(reason)) }
    finally { setBusy(false) }
  }

  async function activate(id: string) {
    setBusy(true); setError(''); setNotice('')
    try { const result = await activateAcademicPolicy(id); setNotice(`La politique « ${result.name} » v${result.version} est active.`); await load() }
    catch (reason) { setError(errorMessage(reason)) }
    finally { setBusy(false) }
  }

  async function archive(id: string) {
    setBusy(true); setError(''); setNotice('')
    try { const result = await archiveAcademicPolicy(id); setNotice(`La politique « ${result.name} » v${result.version} a été archivée.`); await load() }
    catch (reason) { setError(errorMessage(reason)) }
    finally { setBusy(false) }
  }

  return (
    <section className="academic-policy" aria-labelledby="academic-policy-title">
      <header className="academic-policy__header">
        <div><p className="academic-setup__eyebrow">Règles propres à l’établissement</p><h2 id="academic-policy-title">Évaluation et notation</h2>
          <p>Définissez vos seuils sans imposer les mêmes règles à toutes les classes. Chaque nouveau dossier conserve la version appliquée à sa création.</p></div>
      </header>
      {error ? <div className="academic-policy__message academic-policy__message--error" role="alert"><p>{error}</p><button type="button" className="academic-policy__secondary" onClick={() => void load()} disabled={loading || busy}>Réessayer</button></div> : null}
      {notice ? <p className="academic-policy__message" role="status">{notice}</p> : null}
      <form className="academic-policy__form" onSubmit={(event) => void submit(event)}>
        <h3>{editingPolicyId ? 'Modifier le brouillon' : 'Créer une version de politique'}</h3>
        <div className="academic-policy__grid">
          <label>Nom de la politique<input value={name} onChange={(event) => setName(event.target.value)} required minLength={2} maxLength={120} /></label>
          <label>Appliquer à<select value={scope} onChange={(event) => { setScope(event.target.value as AcademicPolicyScope); setScopeId('') }}><option value="SCHOOL">Tout l’établissement</option><option value="ACADEMIC_YEAR">Une année scolaire</option><option value="GRADE">Un niveau scolaire</option></select></label>
          {scope !== 'SCHOOL' ? <label>{scope === 'GRADE' ? 'Niveau' : 'Année scolaire'}<select value={scopeId} onChange={(event) => setScopeId(event.target.value)} required><option value="">Choisir…</option>{scopeOptions.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</select>{scope === 'GRADE' && gradeOptions.length === 0 ? <small>Activez d’abord une structure et définissez au moins un niveau.</small> : null}</label> : null}
          <label>Mode d’évaluation<select value={mode} onChange={(event) => setMode(event.target.value as AcademicEvaluationMode)}><option value="NUMERIC">Notes numériques</option><option value="HYBRID">Notes et compétences</option><option value="COMPETENCY">Compétences uniquement</option></select></label>
          {mode !== 'COMPETENCY' ? <><label>Échelle de notation<input type="number" min="1" max="1000" step="0.01" value={scale} onChange={(event) => setScale(event.target.value)} required /></label><label>Moyenne de passage<input type="number" min="0" max={scale || undefined} step="0.01" value={passing} onChange={(event) => setPassing(event.target.value)} required /></label><label>Seuil minimum par matière<input type="number" min="0" max={scale || undefined} step="0.01" value={minimum} onChange={(event) => setMinimum(event.target.value)} required /></label><label>Nombre maximal de matières échouées<input type="number" min="0" max="100" step="1" value={maxFailed} onChange={(event) => setMaxFailed(event.target.value)} required /></label></> : null}
          <label>Précision d’arrondi<input type="number" min="0" max="6" step="1" value={precision} onChange={(event) => setPrecision(event.target.value)} required /></label>
          {mode !== 'NUMERIC' ? <label className="academic-policy__wide">Niveaux de maîtrise (un par ligne)<textarea value={levels} onChange={(event) => setLevels(event.target.value)} rows={4} required /></label> : null}
          <label>Date d’effet<input type="date" value={effectiveFrom} onChange={(event) => setEffectiveFrom(event.target.value)} /></label>
          <label>Fin d’effet (facultatif)<input type="date" value={effectiveTo} min={effectiveFrom || undefined} onChange={(event) => setEffectiveTo(event.target.value)} /></label>
        </div>
        <p className="academic-policy__hint">Une nouvelle version commence en brouillon. Pour la remplacer, archivez d’abord la version active du même périmètre.</p>
        <div className="academic-policy__form-actions">
          <button type="submit" disabled={busy || (scope !== 'SCHOOL' && !scopeId)}>{busy ? 'Enregistrement…' : editingPolicyId ? 'Enregistrer les modifications' : 'Créer le brouillon'}</button>
          {editingPolicyId ? <button type="button" className="academic-policy__secondary" onClick={resetForm} disabled={busy}>Annuler la modification</button> : null}
        </div>
      </form>
      <div className="academic-policy__list">
        <div className="academic-policy__list-heading"><h3>Politiques enregistrées</h3><button type="button" className="academic-policy__secondary" onClick={() => void load()} disabled={loading || busy}>Actualiser</button></div>
        {loading ? <p role="status">Chargement des politiques…</p> : policies.length === 0 ? <p>Aucune politique personnalisée. Les nouveaux dossiers utilisent encore les règles historiques sur 20.</p> : policies.map((policy) => (
          <article className="academic-policy__item" key={policy.id}>
            <div><strong>{policy.name} · v{policy.version}</strong><p>{policy.scope_type === 'SCHOOL' ? 'Établissement' : policy.scope_type === 'GRADE' ? `Niveau · ${gradeOptions.find((item) => item.id === policy.scope_id)?.name ?? 'niveau référencé'}` : `Année · ${years.find((item) => item.id === policy.scope_id)?.label ?? 'année référencée'}`} · {policy.evaluation_mode === 'COMPETENCY' ? 'Compétences' : policy.evaluation_mode === 'HYBRID' ? 'Hybride' : `Sur ${policy.grading_scale}`}</p><small>{policy.effective_from ? `À partir du ${policy.effective_from}` : 'Sans date de début'}{policy.effective_to ? ` · Jusqu’au ${policy.effective_to}` : ''}</small></div>
            <div className="academic-policy__item-actions"><span className={`academic-policy__status academic-policy__status--${policy.status.toLowerCase()}`}>{policy.status === 'ACTIVE' ? 'Active' : policy.status === 'DRAFT' ? 'Brouillon' : 'Archivée'}</span>{policy.status === 'DRAFT' ? <><button type="button" className="academic-policy__secondary" onClick={() => editDraft(policy)} disabled={busy}>Modifier</button><button type="button" onClick={() => void activate(policy.id)} disabled={busy || policies.some((other) => other.id !== policy.id && other.status === 'ACTIVE' && scopeKey(other) === scopeKey(policy))}>Activer</button></> : null}{policy.status === 'ACTIVE' ? <button type="button" className="academic-policy__secondary" onClick={() => void archive(policy.id)} disabled={busy}>Archiver</button> : null}</div>
          </article>
        ))}
      </div>
      <p className="academic-policy__footnote">Les politiques par compétences sont enregistrables, mais leur saisie et leur délibération restent désactivées jusqu’à la livraison du registre de compétences.</p>
    </section>
  )
}
