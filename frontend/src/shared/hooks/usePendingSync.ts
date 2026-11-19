import { useEffect, useState } from "react"
import { getPendingCount } from "../offline/offline-store"
import { onSyncStatusChange, type SyncStatus } from "../offline/sync-manager"

export function usePendingSync() {
  const [count, setCount] = useState(0)
  const [status, setStatus] = useState<SyncStatus>("idle")

  useEffect(() => {
    getPendingCount().then(setCount)
    const interval = setInterval(() => {
      getPendingCount().then(setCount)
    }, 5000)

    const unsub = onSyncStatusChange(setStatus)

    return () => {
      clearInterval(interval)
      unsub()
    }
  }, [])

  return { pendingCount: count, syncStatus: status }
}
