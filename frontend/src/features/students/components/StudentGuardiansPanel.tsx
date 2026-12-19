import { useCallback, useEffect, useState, type FormEvent } from 'react'

import { ApiError } from '../../../shared/api/client'
import {
  addStudentGuardian, endStudentGuardian, listStudentGuardians, updateStudentGuardian,
  type StudentGuardian, type StudentGuardianDraft,
} from '../services/student-guardians.service'

import './StudentGuardiansPanel.css'

const emptyDraft: StudentGuardianDraft = {
  full_name: '', phone: '', email: '', relationship_type: 'LEGAL_GUARDIAN',
  is_emergency_contact: false, can_pick_up: false,
}

function contactDraft(item: StudentGuardian) {
  return { full_name: item.full_name, phone: item.phone ?? '', email: item.email ?? '' }
}

const relationshipLabels: Record<StudentGuardian['relationship_type'], string> = {
  FATHER: 'Père', MOTHER: 'Mère', LEGAL_GUARDIAN: 'Tuteur légal',
  GRANDPARENT: 'Grand-parent', UNCLE_AUNT: 'Oncle / tante', SIBLING: 'Frère / sœur', OTHER: 'Autre',
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 403) return 'Votre rôle ne permet pas de consulter ou modifier les responsables.'
    if (error.status === 404) return 'Le dossier de cet élève ou ce responsable est introuvable.'
    if (error.status === 409) return 'Cette relation existe déjà ou ne peut plus être modifiée.'
    if (error.status === 422 || error.status === 400) return 'Vérifiez les coordonnées et le type de relation.'
  }
  return 'Une erreur est survenue. Réessayez.'
}

export function StudentGuardiansPanel({ studentId }: { studentId: string }) {
  const [items, setItems] = useState<StudentGuardian[]>([])
  const [draft, setDraft] = useState<StudentGuardianDraft>(emptyDraft)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editDraft, setEditDraft] = useState({ full_name: '', phone: '', email: '' })
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      setItems(await listStudentGuardians(studentId))
      setError(null)
    } catch (reason) {
      setError(errorMessage(reason))
    } finally {
      setLoading(false)
    }
  }, [studentId])

  useEffect(() => { queueMicrotask(() => { void refresh() }) }, [refresh])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (saving) return
    setSaving(true)
    setError(null)
    setNotice(null)
    try {
      await addStudentGuardian(studentId, draft)
      setDraft(emptyDraft)
      setNotice('Responsable ajouté au dossier administratif.')
      await refresh()
    } catch (reason) {
      setError(errorMessage(reason))
    } finally {
      setSaving(false)
    }
  }

  function beginEdit(item: StudentGuardian) {
    setEditingId(item.relationship_id)
    setEditDraft(contactDraft(item))
    setError(null)
    setNotice(null)
  }

  async function saveEdit(event: FormEvent<HTMLFormElement>, relationshipId: string) {
    event.preventDefault()
    if (saving) return
    setSaving(true)
    setError(null)
    setNotice(null)
    try {
      await updateStudentGuardian(studentId, relationshipId, editDraft)
      setEditingId(null)
      setNotice('Coordonnées mises à jour et journalisées pour les élèves associés à ce responsable.')
      await refresh()
    } catch (reason) {
      setError(errorMessage(reason))
    } finally {
      setSaving(false)
    }
  }

  async function endLink(item: StudentGuardian) {
    if (saving || item.status !== 'ACTIVE') return
    setSaving(true)
    setError(null)
    try {
      await endStudentGuardian(studentId, item.relationship_id)
      setNotice('Relation clôturée. L’historique administratif est conservé.')
      await refresh()
    } catch (reason) {
      setError(errorMessage(reason))
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="student-guardians" aria-labelledby="student-guardians-title">
      <header className="student-guardians__header">
        <div>
          <h2 id="student-guardians-title">Responsables légaux et contacts</h2>
          <p>Coordonnées, lien avec l’élève et autorisations pratiques.</p>
        </div>
        <span>{items.filter((item) => item.status === 'ACTIVE').length} actif(s)</span>
      </header>

      {loading ? <p role="status">Chargement des responsables…</p> : null}
      {!loading && items.length === 0 ? <p className="student-guardians__empty">Aucun responsable n’est encore enregistré.</p> : null}
      {items.length > 0 ? (
        <div className="student-guardians__list">
          {items.map((item) => (
            <article className="student-guardians__item" key={item.relationship_id}>
              <div className="student-guardians__identity">
                <strong>{item.full_name}</strong>
                <span>{relationshipLabels[item.relationship_type]}</span>
                <small>{[item.phone, item.email].filter(Boolean).join(' · ') || 'Aucun contact'}</small>
              </div>
              <div className="student-guardians__flags">
                {item.is_emergency_contact ? <span>Contact d’urgence</span> : null}
                {item.can_pick_up ? <span>Autorisé à récupérer l’élève</span> : null}
                {item.status === 'ENDED' ? <span className="student-guardians__ended">Relation clôturée</span> : null}
              </div>
              {editingId === item.relationship_id ? (
                <form className="student-guardians__edit" onSubmit={(event) => void saveEdit(event, item.relationship_id)}>
                  <label>Nom complet<input required minLength={2} maxLength={160} value={editDraft.full_name} onChange={(event) => setEditDraft((value) => ({ ...value, full_name: event.target.value }))} /></label>
                  <label>Téléphone<input type="tel" maxLength={40} value={editDraft.phone} onChange={(event) => setEditDraft((value) => ({ ...value, phone: event.target.value }))} /></label>
                  <label>E-mail<input type="email" maxLength={254} value={editDraft.email} onChange={(event) => setEditDraft((value) => ({ ...value, email: event.target.value }))} /></label>
                  <div className="student-guardians__actions">
                    <button type="submit" disabled={saving || (!editDraft.phone.trim() && !editDraft.email.trim())}>{saving ? 'Enregistrement…' : 'Enregistrer'}</button>
                    <button type="button" disabled={saving} onClick={() => setEditingId(null)}>Annuler</button>
                  </div>
                </form>
              ) : null}
              {item.status === 'ACTIVE' && editingId !== item.relationship_id ? (
                <div className="student-guardians__actions">
                  <button type="button" disabled={saving} onClick={() => beginEdit(item)}>Modifier</button>
                  <button type="button" disabled={saving} onClick={() => void endLink(item)}>Clôturer</button>
                </div>
              ) : null}
            </article>
          ))}
        </div>
      ) : null}

      <form className="student-guardians__form" onSubmit={(event) => void submit(event)}>
        <h3>Ajouter un responsable</h3>
        <div className="student-guardians__fields">
          <label>Nom complet<input required minLength={2} maxLength={160} value={draft.full_name} onChange={(event) => setDraft((value) => ({ ...value, full_name: event.target.value }))} /></label>
          <label>Relation<select value={draft.relationship_type} onChange={(event) => setDraft((value) => ({ ...value, relationship_type: event.target.value as StudentGuardianDraft['relationship_type'] }))}>
            {Object.entries(relationshipLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select></label>
          <label>Téléphone<input type="tel" maxLength={40} value={draft.phone} onChange={(event) => setDraft((value) => ({ ...value, phone: event.target.value }))} /></label>
          <label>E-mail<input type="email" maxLength={254} value={draft.email} onChange={(event) => setDraft((value) => ({ ...value, email: event.target.value }))} /></label>
        </div>
        <div className="student-guardians__checks">
          <label><input type="checkbox" checked={draft.is_emergency_contact} onChange={(event) => setDraft((value) => ({ ...value, is_emergency_contact: event.target.checked }))} /> Contact d’urgence</label>
          <label><input type="checkbox" checked={draft.can_pick_up} onChange={(event) => setDraft((value) => ({ ...value, can_pick_up: event.target.checked }))} /> Autorisé à récupérer l’élève</label>
        </div>
        <p className="student-guardians__hint">Au moins un moyen de contact est requis : téléphone ou e-mail.</p>
        <button type="submit" disabled={saving || (!draft.phone.trim() && !draft.email.trim())}>{saving ? 'Enregistrement…' : 'Ajouter le responsable'}</button>
      </form>

      {error ? <p className="student-guardians__message" role="alert">{error}</p> : null}
      {notice ? <p className="student-guardians__notice" role="status">{notice}</p> : null}
    </section>
  )
}
