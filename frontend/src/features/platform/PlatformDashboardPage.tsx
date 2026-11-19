import { useEffect, useState } from "react"
import {
  fetchPlatformDashboard,
  suspendTenant,
  activateTenant,
  type PlatformDashboard,
} from "./platform.service"
import styles from "./PlatformDashboardPage.module.css"

export default function PlatformDashboardPage() {
  const [dashboard, setDashboard] = useState<PlatformDashboard | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")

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

  if (loading) return <div>Chargement du cockpit SaaS...</div>
  if (error) return <div className={styles.error}>{error}</div>
  if (!dashboard) return null

  return (
    <div className={styles.page} data-testid="platform-dashboard">
      <h1 className={styles.title}>🏢 Cockpit Super-Admin SaaS</h1>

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
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
