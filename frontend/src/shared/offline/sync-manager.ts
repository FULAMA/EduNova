import { getPendingRecords, markAsSynced } from "./offline-store"
import { apiRequest } from "../api/client"

export type SyncStatus = "idle" | "syncing" | "error" | "success"

let currentStatus: SyncStatus = "idle"
const listeners: Set<(status: SyncStatus) => void> = new Set()

function notify(status: SyncStatus) {
  currentStatus = status
  listeners.forEach((fn) => fn(status))
}

export function onSyncStatusChange(fn: (status: SyncStatus) => void): () => void {
  listeners.add(fn)
  return () => listeners.delete(fn)
}

export function getSyncStatus(): SyncStatus {
  return currentStatus
}

export async function syncPendingRecords(): Promise<{ synced: number; errors: number }> {
  const pending = await getPendingRecords()
  if (pending.length === 0) {
    notify("idle")
    return { synced: 0, errors: 0 }
  }

  notify("syncing")
  let synced = 0
  let errors = 0

  // Group by store type
  const attendanceRecords = pending.filter((r) => r.store === "attendance")

  if (attendanceRecords.length > 0) {
    try {
      const result = await apiRequest<{ synced: number; errors?: unknown[] }>("/sync/attendance/batch", {
        method: "POST",
        authenticated: true,
        body: JSON.stringify(attendanceRecords.map((r) => r.data)),
      })
      synced += result.synced || 0
      errors += result.errors?.length || 0
      await markAsSynced(attendanceRecords.map((r) => r.id))
    } catch {
      errors += attendanceRecords.length
    }
  }

  notify(errors > 0 ? "error" : "success")
  return { synced, errors }
}

export function startPeriodicSync(intervalMs = 30000): () => void {
  const id = setInterval(() => {
    if (navigator.onLine) {
      syncPendingRecords()
    }
  }, intervalMs)
  return () => clearInterval(id)
}
