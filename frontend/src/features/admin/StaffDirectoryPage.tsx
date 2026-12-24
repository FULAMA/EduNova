import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import { ApiError } from '../../shared/api/client'
import { listStaffDirectory, type StaffDirectoryFilters, type StaffMember } from './staff.service'

import './StaffDirectoryPage.css'

const PAGE_SIZE = 25
const roleLabels: Record<StaffMember['role'], string> = {
  ADMIN: 'Administrateur',
  DIRECTION: 'Direction',
  SECRETARIAT: 'Secrétariat',
  PROF: 'Enseignant',
  ACCOUNTANT: 'Comptable',
  CASHIER: 'Caissier',
}
const statusLabels: Record<StaffMember['membership_status'], string> = {
  PENDING: 'En attente',
  ACTIVE: 'Actif',
  SUSPENDED: 'Suspendu',
  REVOKED: 'Révoqué',
}

export default function StaffDirectoryPage() {
  const [items, setItems] = useState<StaffMember[]>([])
  const [role, setRole] = useState<StaffDirectoryFilters['role']>('')
  const [status, setStatus] = useState<StaffDirectoryFilters['status']>('')
  const [search, setSearch] = useState('')
  const [applied, setApplied] = useState<StaffDirectoryFilters>({})
  const [offset, setOffset] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const refresh = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      setItems(await listStaffDirectory({ ...applied, limit: PAGE_SIZE, offset }))
    } catch (cause) {
      setItems([])
      setError(cause instanceof ApiError ? cause.message : 'Impossible de charger le personnel.')
    } finally {
      setLoading(false)
    }
  }, [applied, offset])

  useEffect(() => {
    let active = true
    queueMicrotask(() => { if (active) void refresh() })
    return () => { active = false }
  }, [refresh])

  function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setOffset(0)
    setApplied({ role, status, search })
  }

  function resetFilters() {
    setRole('')
    setStatus('')
    setSearch('')
    setOffset(0)
    setApplied({})
  }

  return (
    <section className="staff-directory" aria-labelledby="staff-directory-title">
      <header className="staff-directory__header">
        <div>
          <p className="staff-directory__eyebrow">Administration · Ressources humaines</p>
          <h1 id="staff-directory-title">Personnel et accès</h1>
          <p>Consultez les comptes rattachés à votre établissement, leurs fonctions et leur niveau de sécurité.</p>
        </div>
        <button type="button" onClick={() => void refresh()} disabled={loading}>Actualiser</button>
      </header>

      <div className="staff-directory__metrics" aria-label="Effectif affiché">
        <article><span>Membres affichés</span><strong>{items.length}</strong></article>
        <article><span>Accès actifs</span><strong>{items.filter((item) => item.membership_status === 'ACTIVE' && item.account_active).length}</strong></article>
        <article><span>Double authentification</span><strong>{items.filter((item) => item.two_factor_enabled).length}</strong></article>
      </div>

      <form className="staff-directory__filters" onSubmit={applyFilters}>
        <label>Rechercher par e-mail
          <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="nom@ecole.cd" />
        </label>
        <label>Fonction
          <select value={role} onChange={(event) => setRole(event.target.value as typeof role)}>
            <option value="">Toutes les fonctions</option>
            <option value="ADMIN">Administrateur</option>
            <option value="DIRECTION">Direction</option>
            <option value="PROF">Enseignant</option>
            <option value="ACCOUNTANT">Comptable</option>
            <option value="CASHIER">Caissier</option>
          </select>
        </label>
        <label>Accès établissement
          <select value={status} onChange={(event) => setStatus(event.target.value as typeof status)}>
            <option value="">Tous les statuts</option>
            <option value="PENDING">En attente</option>
            <option value="ACTIVE">Actif</option>
            <option value="SUSPENDED">Suspendu</option>
            <option value="REVOKED">Révoqué</option>
          </select>
        </label>
        <div className="staff-directory__filter-actions">
          <button type="submit">Filtrer</button>
          <button type="button" className="staff-directory__secondary" onClick={resetFilters}>Réinitialiser</button>
        </div>
      </form>

      {error ? <p className="staff-directory__error" role="alert">{error}</p> : null}
      {loading ? <p role="status" aria-busy="true">Chargement du personnel…</p> : null}
      {!loading && items.length === 0 ? (
        <div className="staff-directory__empty">
          <h2>Aucun membre trouvé</h2>
          <p>Les comptes du personnel rattachés à cet établissement apparaîtront ici.</p>
        </div>
      ) : null}

      {!loading && items.length > 0 ? (
        <>
          <div className="staff-directory__table-wrap">
            <table className="staff-directory__table">
              <thead><tr><th>Compte</th><th>Fonction</th><th>Accès établissement</th><th>Compte utilisateur</th><th>Authentification</th></tr></thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.membership_id}>
                    <td><strong>{item.email}</strong><small>{item.user_id}</small></td>
                    <td>{roleLabels[item.role]}</td>
                    <td><span className={`staff-directory__status staff-directory__status--${item.membership_status.toLowerCase()}`}>{statusLabels[item.membership_status]}</span></td>
                    <td>{item.account_status === 'ACTIVE' ? 'Actif' : item.account_status === 'PENDING' ? 'En attente' : item.account_status === 'SUSPENDED' ? 'Suspendu' : 'Désactivé'}</td>
                    <td>{item.two_factor_enabled ? '2FA activée' : '2FA non activée'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <nav className="staff-directory__pagination" aria-label="Pagination du personnel">
            <button type="button" className="staff-directory__secondary" disabled={offset === 0 || loading} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}>Précédent</button>
            <span>Page {Math.floor(offset / PAGE_SIZE) + 1}</span>
            <button type="button" disabled={items.length < PAGE_SIZE || loading} onClick={() => setOffset(offset + PAGE_SIZE)}>Suivant</button>
          </nav>
        </>
      ) : null}
      <p className="staff-directory__footnote">Données limitées au personnel de l'établissement actif. Les droits effectifs restent contrôlés par le serveur.</p>
    </section>
  )
}
