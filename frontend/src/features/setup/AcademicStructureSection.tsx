import { Icon } from '../../shared/components/Icon'
import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'

import { ApiError } from '../../shared/api/client'
import { listAcademicClasses, type AcademicClass } from '../classes/classes.service'
import {
  activateAcademicStructure,
  addAcademicStructureNode,
  deleteAcademicStructureNode,
  assignClassToAcademicGrade,
  createAcademicStructure,
  listAcademicClassStructureAssignments,
  listAcademicStructures,
  updateAcademicStructureNode,
  type AcademicStructure,
  type AcademicStructureNode,
  type ClassStructureAssignment,
} from './academic-structure.service'

const DEFAULT_STRUCTURE_NAME = 'Structure scolaire RDC'

function messageFor(error: unknown): string {
  if (error instanceof ApiError) return error.message
  return 'Une erreur est survenue. Vérifiez la connexion puis réessayez.'
}

export function AcademicStructureSection({ onProgressChange }: { onProgressChange?: () => void | Promise<void> }) {
  const [profiles, setProfiles] = useState<AcademicStructure[]>([])
  const [classes, setClasses] = useState<AcademicClass[]>([])
  const [assignments, setAssignments] = useState<ClassStructureAssignment[]>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [customStructureOpen, setCustomStructureOpen] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [name, setName] = useState(DEFAULT_STRUCTURE_NAME)
  const [template, setTemplate] = useState<'RDC_2026' | 'CUSTOM'>('RDC_2026')
  const [selectedProfileId, setSelectedProfileId] = useState('')
  const [nodeType, setNodeType] = useState<'CYCLE' | 'PATHWAY' | 'GRADE'>('CYCLE')
  const [nodeCode, setNodeCode] = useState('')
  const [nodeName, setNodeName] = useState('')
  const [parentId, setParentId] = useState('')
  const [classId, setClassId] = useState('')
  const [gradeId, setGradeId] = useState('')
  const [editingNodeId, setEditingNodeId] = useState('')
  const [pendingDeleteNodeId, setPendingDeleteNodeId] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [nextProfiles, nextClasses] = await Promise.all([
        listAcademicStructures(),
        listAcademicClasses(),
      ])
      setProfiles(nextProfiles)
      setClasses(nextClasses.filter((item) => item.active))
      const active = nextProfiles.find((item) => item.status === 'ACTIVE')
      setSelectedProfileId((current) =>
        nextProfiles.some((item) => item.id === current) ? current : active?.id ?? '',
      )
      if (active) {
        setAssignments(await listAcademicClassStructureAssignments(active.id))
      } else {
        setAssignments([])
      }
    } catch (reason) {
      setError(messageFor(reason))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void Promise.resolve().then(load) }, [load])

  const selectedProfile = profiles.find((item) => item.id === selectedProfileId)
  const parentOptions = useMemo(() => {
    if (!selectedProfile) return []
    if (nodeType === 'PATHWAY') return selectedProfile.nodes.filter((node) => node.node_type === 'CYCLE')
    if (nodeType === 'GRADE') return selectedProfile.nodes.filter((node) => node.node_type === 'CYCLE' || node.node_type === 'PATHWAY')
    return []
  }, [nodeType, selectedProfile])
  const gradeOptions = selectedProfile?.nodes.filter((node) => node.node_type === 'GRADE') ?? []
  const assignedClassIds = new Set(assignments.map((item) => item.academic_class_id))
  const unassignedClasses = classes.filter((item) => !assignedClassIds.has(item.id))

  async function submitProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true); setError(''); setSuccess('')
    try {
      await createAcademicStructure(name, template === 'RDC_2026' ? 'RDC_2026' : null)
      setName(DEFAULT_STRUCTURE_NAME)
      setTemplate('RDC_2026')
      setCustomStructureOpen(false)
      setSuccess(template === 'RDC_2026'
        ? 'Le modèle RDC a été copié. Vous pouvez maintenant l’adapter.'
        : 'Votre structure personnalisée a été créée.')
      await load()
      await onProgressChange?.()
    } catch (reason) {
      setError(messageFor(reason))
    } finally { setBusy(false) }
  }

  async function submitNode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selectedProfile) return
    setBusy(true); setError(''); setSuccess('')
    try {
      const existingNode = selectedProfile.nodes.find((node) => node.id === editingNodeId)
      const payload = {
        node_type: nodeType,
        code: nodeCode,
        name: nodeName,
        parent_node_id: nodeType === 'CYCLE' ? null : parentId || null,
        sort_order: editingNodeId
          ? selectedProfile.nodes.find((node) => node.id === editingNodeId)?.sort_order ?? selectedProfile.nodes.length + 1
          : selectedProfile.nodes.length + 1,
        duration_years: existingNode?.duration_years ?? null,
        official_reference: existingNode?.official_reference ?? null,
        reference_status: existingNode?.reference_status ?? 'CUSTOM',
        metadata: existingNode?.metadata ?? {},
      }
      if (editingNodeId) {
        await updateAcademicStructureNode(selectedProfile.id, editingNodeId, payload)
        setSuccess('Élément modifié.')
      } else {
        await addAcademicStructureNode(selectedProfile.id, payload)
        setSuccess('Élément ajouté à votre structure.')
      }
      setNodeCode(''); setNodeName(''); setParentId(''); setEditingNodeId('')
      await load()
    } catch (reason) { setError(messageFor(reason)) }
    finally { setBusy(false) }
  }

  function selectProfile(profileId: string) {
    setSelectedProfileId(profileId)
    setEditingNodeId('')
    setPendingDeleteNodeId('')
    setNodeCode(''); setNodeName(''); setParentId('')
  }

  function editNode(node: AcademicStructureNode) {
    setEditingNodeId(node.id)
    setNodeType(node.node_type)
    setNodeCode(node.code)
    setNodeName(node.name)
    setParentId(node.parent_node_id ?? '')
    setPendingDeleteNodeId('')
  }

  function requestDeleteNode(nodeId: string) {
    setPendingDeleteNodeId(nodeId)
    setEditingNodeId('')
    setNodeCode(''); setNodeName(''); setParentId('')
  }

  async function removeNode(profileId: string, nodeId: string) {
    setBusy(true); setError(''); setSuccess('')
    try {
      await deleteAcademicStructureNode(profileId, nodeId)
      setPendingDeleteNodeId('')
      if (editingNodeId === nodeId) {
        setEditingNodeId(''); setNodeCode(''); setNodeName(''); setParentId('')
      }
      setSuccess('Élément supprimé du brouillon.')
      await load()
    } catch (reason) { setError(messageFor(reason)) }
    finally { setBusy(false) }
  }

  async function activate(profileId: string) {
    setBusy(true); setError(''); setSuccess('')
    try {
      await activateAcademicStructure(profileId)
      setSuccess('La structure est maintenant active pour votre établissement.')
      await load()
      await onProgressChange?.()
    } catch (reason) { setError(messageFor(reason)) }
    finally { setBusy(false) }
  }

  async function assignClass(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selectedProfile || !classId || !gradeId) return
    setBusy(true); setError(''); setSuccess('')
    try {
      await assignClassToAcademicGrade(classId, selectedProfile.id, gradeId)
      setSuccess('La classe a été rattachée au niveau choisi.')
      setClassId(''); setGradeId('')
      setAssignments(await listAcademicClassStructureAssignments(selectedProfile.id))
    } catch (reason) { setError(messageFor(reason)) }
    finally { setBusy(false) }
  }

  return (
    <section id="academic-structure" className="academic-setup__structure" aria-labelledby="academic-structure-title">
      <div className="academic-setup__structure-heading">
        <div>
          <p className="academic-setup__eyebrow">Personnalisation de l’établissement</p>
          <h2 id="academic-structure-title">Structure scolaire</h2>
          <p>Choisissez le modèle RDC comme point de départ ou créez votre propre organisation. Rien n’est imposé.</p>
        </div>
      </div>

      {error ? <p className="academic-setup__structure-message academic-setup__structure-message--error" role="alert">{error}</p> : null}
      {success ? <p className="academic-setup__structure-message" role="status">{success}</p> : null}

      <form className="academic-setup__structure-create" onSubmit={(event) => void submitProfile(event)}>
        {profiles.length === 0 ? (
          <div className="academic-setup__recommended-structure">
            <div>
              <strong>Modèle RDC prêt à adapter</strong>
              <p>Il fournit les cycles et niveaux de départ. Vous pourrez les vérifier avant l’activation.</p>
            </div>
            <button type="submit" disabled={busy}>{busy ? 'Création…' : 'Créer le modèle RDC'}</button>
          </div>
        ) : null}
        <details
          className="academic-setup__custom-structure"
          open={customStructureOpen}
          onToggle={(event) => setCustomStructureOpen(event.currentTarget.open)}
        >
          <summary>{profiles.length === 0 ? 'Personnaliser avant de commencer' : 'Créer une autre structure'}</summary>
          <div className="academic-setup__custom-structure-fields">
            <label>
              Nom de la structure
              <input value={name} onChange={(event) => setName(event.target.value)} minLength={2} maxLength={120} required placeholder="Ex. Organisation académique 2026-2027" />
            </label>
            <label>
              Point de départ
              <select value={template} onChange={(event) => {
                const nextTemplate = event.target.value as 'RDC_2026' | 'CUSTOM'
                setTemplate(nextTemplate)
                if (nextTemplate === 'CUSTOM' && name === DEFAULT_STRUCTURE_NAME) setName('')
                if (nextTemplate === 'RDC_2026' && !name.trim()) setName(DEFAULT_STRUCTURE_NAME)
              }}>
                <option value="RDC_2026">Modèle de référence RDC (modifiable)</option>
                <option value="CUSTOM">Structure entièrement personnalisée</option>
              </select>
            </label>
            <button type="submit" disabled={busy}>{busy ? 'Création…' : template === 'RDC_2026' ? 'Créer le modèle RDC' : 'Créer ma structure'}</button>
          </div>
        </details>
      </form>

      {loading ? <p role="status">Chargement des structures…</p> : profiles.length === 0 ? (
        <p className="academic-setup__structure-empty">Aucune structure n’a encore été créée. Commencez par choisir un modèle ou créez la vôtre.</p>
      ) : (
        <div className="academic-setup__structure-list">
          {profiles.map((profile) => (
            <article className="academic-setup__structure-card" key={profile.id}>
              <div className="academic-setup__structure-card-heading">
                <div>
                  <h3>{profile.name}</h3>
                  <p>Version {profile.version} · {profile.nodes.length} élément(s)</p>
                </div>
                <span className={`academic-setup__structure-status academic-setup__structure-status--${profile.status.toLowerCase()}`}>
                  {profile.status === 'ACTIVE' ? 'Active' : profile.status === 'DRAFT' ? 'Brouillon' : 'Archivée'}
                </span>
              </div>
              {profile.template_key ? <p className="academic-setup__structure-origin">Copie du modèle RDC {profile.template_version} — personnalisable avant activation.</p> : null}
              <ul className="academic-setup__node-list">
                {profile.nodes.map((node) => (
                  <li key={node.id} className={`academic-setup__node academic-setup__node--${node.node_type.toLowerCase()}`}>
                    <span>{node.node_type === 'CYCLE' ? 'Cycle' : node.node_type === 'PATHWAY' ? 'Parcours' : 'Niveau'}</span>
                    <strong>{node.name}</strong>
                    {profile.status === 'DRAFT' ? (
                      <span className="academic-setup__node-actions">
                        <button type="button" className="academic-setup__secondary-button" onClick={() => editNode(node)} disabled={busy}>
                          Modifier
                        </button>
                        {pendingDeleteNodeId === node.id ? (
                          <>
                            <button type="button" onClick={() => void removeNode(profile.id, node.id)} disabled={busy}>Confirmer</button>
                            <button type="button" className="academic-setup__secondary-button" onClick={() => setPendingDeleteNodeId('')} disabled={busy}>Annuler</button>
                          </>
                        ) : (
                          <button type="button" className="academic-setup__secondary-button" onClick={() => requestDeleteNode(node.id)} disabled={busy}>
                            Supprimer
                          </button>
                        )}
                      </span>
                    ) : null}
                  </li>
                ))}
              </ul>
              {profile.status === 'DRAFT' ? (
                <>
                  {selectedProfileId === profile.id ? (
                    <form className="academic-setup__node-form" onSubmit={(event) => void submitNode(event)}>
                      <h4>{editingNodeId ? 'Modifier un élément' : 'Ajouter un élément'}</h4>
                      <label>Type
                        <select value={nodeType} disabled={busy || Boolean(editingNodeId)} onChange={(event) => { setNodeType(event.target.value as typeof nodeType); setParentId('') }}>
                          <option value="CYCLE">Cycle</option>
                          <option value="PATHWAY">Parcours / filière</option>
                          <option value="GRADE">Niveau de progression</option>
                        </select>
                      </label>
                      {nodeType !== 'CYCLE' ? (
                        <label>Rattacher à
                          <select value={parentId} onChange={(event) => setParentId(event.target.value)} required>
                            <option value="">Choisir un parent</option>
                            {parentOptions.map((parent) => <option key={parent.id} value={parent.id}>{parent.name}</option>)}
                          </select>
                        </label>
                      ) : null}
                      <label>Code
                        <input value={nodeCode} onChange={(event) => setNodeCode(event.target.value.toUpperCase())} required maxLength={40} pattern="[A-Z0-9_-]+" placeholder="Ex. CYCLE_A" />
                      </label>
                      <label>Libellé
                        <input value={nodeName} onChange={(event) => setNodeName(event.target.value)} required maxLength={120} placeholder="Nom affiché aux utilisateurs" />
                      </label>
                      <button type="submit" disabled={busy || (nodeType !== 'CYCLE' && !parentId)}>
                        {editingNodeId ? 'Enregistrer les modifications' : 'Ajouter'}
                      </button>
                      {editingNodeId ? (
                        <button type="button" className="academic-setup__secondary-button" onClick={() => { setEditingNodeId(''); setNodeCode(''); setNodeName(''); setParentId('') }} disabled={busy}>
                          Annuler la modification
                        </button>
                      ) : null}
                    </form>
                  ) : (
                    <button type="button" className="academic-setup__secondary-button" onClick={() => selectProfile(profile.id)}>Personnaliser</button>
                  )}
                  <button type="button" onClick={() => void activate(profile.id)} disabled={busy || Boolean(editingNodeId) || Boolean(pendingDeleteNodeId) || !profile.nodes.some((node) => node.node_type === 'GRADE')}>
                    Activer cette structure
                  </button>
                </>
              ) : null}
            </article>
          ))}
        </div>
      )}

      {selectedProfile?.status === 'ACTIVE' ? (
        <details className="academic-setup__optional-mapping">
          <summary>Rattacher des classes à leurs niveaux <span>Facultatif</span></summary>
          <div className="academic-setup__class-mapping">
            <p>Utile pour organiser les parcours et les évaluations. Les classes existantes restent inchangées tant que vous ne les rattachez pas ici.</p>
            <form onSubmit={(event) => void assignClass(event)}>
              <label>Classe
                <select value={classId} onChange={(event) => setClassId(event.target.value)} required>
                  <option value="">Choisir une classe</option>
                  {unassignedClasses.map((item: AcademicClass) => <option key={item.id} value={item.id}>{item.name}</option>)}
                </select>
              </label>
              <label>Niveau
                <select value={gradeId} onChange={(event) => setGradeId(event.target.value)} required>
                  <option value="">Choisir un niveau</option>
                  {gradeOptions.map((grade: AcademicStructureNode) => <option key={grade.id} value={grade.id}>{grade.name}</option>)}
                </select>
              </label>
              <button type="submit" disabled={busy || !classId || !gradeId}>Rattacher la classe</button>
            </form>
            {assignments.length ? (
              <ul className="academic-setup__assignment-list">
                {assignments.map((assignment) => <li key={assignment.academic_class_id}>{assignment.class_name} <Icon name="arrow-right" size={15} /> {assignment.grade_name}</li>)}
              </ul>
            ) : <p>Aucune classe n’est encore rattachée à un niveau.</p>}
          </div>
        </details>
      ) : null}
    </section>
  )
}
