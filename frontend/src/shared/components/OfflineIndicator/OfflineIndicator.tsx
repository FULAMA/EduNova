import { useOnlineStatus } from "../../hooks/useOnlineStatus"
import { usePendingSync } from "../../hooks/usePendingSync"
import styles from "./OfflineIndicator.module.css"

export function OfflineIndicator() {
  const online = useOnlineStatus()
  const { pendingCount, syncStatus } = usePendingSync()

  if (online && pendingCount === 0) return null

  return (
    <div className={styles.container} data-testid="offline-indicator">
      {!online && (
        <div className={styles.offlineBadge}>
          <span className={styles.dot} />
          Mode hors-ligne
        </div>
      )}
      {pendingCount > 0 && (
        <div className={styles.syncBadge} data-testid="pending-sync-badge">
          {syncStatus === "syncing" ? "⟳ " : ""}
          {pendingCount} en attente de synchronisation
        </div>
      )}
    </div>
  )
}
