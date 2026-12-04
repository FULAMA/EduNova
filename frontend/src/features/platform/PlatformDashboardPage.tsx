import { useEffect, useState, type FormEvent } from "react"
import {
  fetchPlatformDashboard,
  suspendTenant,
  activateTenant,
  createTenant,
  type PlatformDashboard,
} from "./platform.service"
import styles from "./PlatformDashboardPage.module.css"

export default function PlatformDashboardPage() {
  const [dashboard, setDashboard] = useState<PlatformDashboard | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [creating, setCreating] = useState(false)
  const [createMessage, setCreateMessage] = useState("")
  const [createdTenantLink, setCreatedTenantLink] = useState("")
  const [form, setForm] = useState({
    school_name: "",
    admin_name: "",
    email: "",
    password: "",
  })

  useEffect(() => {
    fetchPlatformDashboard()
      .then(setDashboard)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false))
  }, [])

  async function handleSuspend(tenantId: string) {
    try {
      await suspendTenant(tenantId)
      const updated = await fetchPlatformDashboard()
      setDashboard(updated)
    } catch (e) {
      setError(e instanceof Error ? e.message : "Erreur")
    }
  }

  async function handleActivate(tenantId: string) {
    try {
      await activateTenant(tenantId)
      const updated = await fetchPlatformDashboard()
      setDashboard(updated)
    } catch (e) {
      setError(e instanceof Error ? e.message : "Erreur")
    }
  }

  async function handleCreateTenant(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setCreating(true)
    setCreateMessage("")
    setCreatedTenantLink("")
    try {
      const created = await createTenant(form)
      const link = `${window.location.origin}/login?tenant=${encodeURIComponent(created.tenant_id)}`
      setCreatedTenantLink(link)
      setCreateMessage(`Établissement « ${created.tenant_name} » créé avec succès.`)
      setForm({ school_name: "", admin_name: "", email: "", password: "" })
      setDashboard(await fetchPlatformDashboard())
    } catch (reason) {
      setCreateMessage(reason instanceof Error ? reason.message : "Impossible de créer l’établissement.")
    } finally {
      setCreating(false)
    }
  }

  async function copyText(text: string) {
    try {
      await navigator.clipboard.writeText(text)
      setCreateMessage("Lien PWA copié dans le presse-papiers.")
    } catch {
      setCreateMessage("Copiez manuellement le lien affiché.")
    }
  }

  if (loading) return <div>Chargement du cockpit SaaS...</div>
  if (error) return <div className={styles.error}>{error}</div>
  if (!dashboard) return null

  return (
    <div className={styles.page} data-testid="platform-dashboard">
      <h1 className={styles.title}>🏢 Cockpit Super-Admin SaaS</h1>

      <section className={styles.createPanel} aria-labelledby="create-tenant-title">
        <div>
          <p className={styles.createEyebrow}>Nouvel établissement</p>
          <h2 id="create-tenant-title" className={styles.subtitle}>Créer un tenant directement</h2>
        </div>
        <form className={styles.createForm} onSubmit={handleCreateTenant}>
          <label>
            Nom de l’établissement
            <input
              value={form.school_name}
              onChange={(event) => setForm((current) => ({ ...current, school_name: event.target.value }))}
              minLength={2}
              required
            />
          </label>
          <label>
            Nom du responsable
            <input
              value={form.admin_name}
              onChange={(event) => setForm((current) => ({ ...current, admin_name: event.target.value }))}
              minLength={2}
              required
            />
          </label>
          <label>
            E-mail administrateur
            <input
              type="email"
              value={form.email}
              onChange={(event) => setForm((current) => ({ ...current, email: event.target.value }))}
              required
            />
          </label>
          <label>
            Mot de passe initial
            <input
              type="password"
              value={form.password}
              onChange={(event) => setForm((current) => ({ ...current, password: event.target.value }))}
              minLength={8}
              required
            />
          </label>
          <button type="submit" disabled={creating} className={styles.createButton}>
            {creating ? "Création…" : "Créer l’établissement"}
          </button>
        </form>
        {createMessage ? <p role="status" className={styles.createMessage}>{createMessage}</p> : null}
        {createdTenantLink ? (
          <div className={styles.linkBox}>
            <span>Lien PWA prérempli pour cet établissement</span>
            <input readOnly value={createdTenantLink} onFocus={(event) => event.currentTarget.select()} />
            <button type="button" onClick={() => void copyText(createdTenantLink)}>Copier le lien</button>
          </div>
        ) : null}
      </section>

      <div className={styles.statsGrid}>
        <div className={styles.statCard}>
          <span className={styles.statValue}>{dashboard.total_tenants}</span>
          <span className={styles.statLabel}>Établissements</span>
        </div>
        <div className={styles.statCard}>
          <span className={styles.statValue}>{dashboard.active_tenants}</span>
          <span className={styles.statLabel}>Actifs</span>
        </div>
        <div className={styles.statCard}>
          <span className={styles.statValue}>{dashboard.suspended_tenants}</span>
          <span className={styles.statLabel}>Suspendus</span>
        </div>
        <div className={styles.statCard}>
          <span className={styles.statValue}>{dashboard.total_students}</span>
          <span className={styles.statLabel}>Élèves total</span>
        </div>
        <div className={styles.statCard}>
          <span className={styles.statValue}>
            {(dashboard.total_revenue_cents / 100).toLocaleString("fr-FR")} {dashboard.tenants[0]?.currency || "XAF"}
          </span>
          <span className={styles.statLabel}>Revenu mensuel</span>
        </div>
      </div>

      <h2 className={styles.subtitle}>Établissements abonnés</h2>
      <table className={styles.table}>
        <thead>
          <tr>
            <th>Établissement</th>
            <th>Plan</th>
            <th>Statut</th>
            <th>Élèves</th>
            <th>Utilisateurs</th>
            <th>Prix</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {dashboard.tenants.map((t) => (
            <tr key={t.tenant_id}>
              <td>{t.tenant_name}</td>
              <td><span className={styles.planBadge}>{t.plan}</span></td>
              <td>
                <span className={t.status === "ACTIVE" ? styles.activeBadge : styles.suspendedBadge}>
                  {t.status}
                </span>
              </td>
              <td>{t.student_count}</td>
              <td>{t.user_count}</td>
              <td>{(t.price_cents / 100).toLocaleString("fr-FR")} {t.currency}</td>
              <td>
                {t.status === "ACTIVE" ? (
                  <button onClick={() => handleSuspend(t.tenant_id)} className={styles.suspendBtn}>
                    Suspendre
                  </button>
                ) : (
                  <button onClick={() => handleActivate(t.tenant_id)} className={styles.activateBtn}>
                    Activer
                  </button>
                )}
                <button
                  type="button"
                  className={styles.linkButton}
                  onClick={() => void copyText(`${window.location.origin}/login?tenant=${encodeURIComponent(t.tenant_id)}`)}
                >
                  Copier lien PWA
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
