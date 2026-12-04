const DB_NAME = "edunova-offline"
const DB_VERSION = 2

interface PendingRecord {
  id: string
  store: string
  data: Record<string, unknown>
  timestamp: number
  synced: 0 | 1
}

function openDB(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === "undefined") {
      reject(new Error("IndexedDB n'est pas disponible dans cet environnement."));
      return
    }
    const request = indexedDB.open(DB_NAME, DB_VERSION)

    request.onupgradeneeded = (event) => {
      const db = request.result
      const transaction = request.transaction
      if (!db.objectStoreNames.contains("pending_sync")) {
        const store = db.createObjectStore("pending_sync", { keyPath: "id" })
        store.createIndex("by_synced", "synced")
        store.createIndex("by_store", "store")
      } else if (event.oldVersion < 2 && transaction) {
        const store = transaction.objectStore("pending_sync")
        if (store.indexNames.contains("by_synced")) store.deleteIndex("by_synced")
        store.createIndex("by_synced", "synced")
        const cursorRequest = store.openCursor()
        cursorRequest.onsuccess = () => {
          const cursor = cursorRequest.result
          if (!cursor) return
          const record = cursor.value as PendingRecord
          record.synced = record.synced ? 1 : 0
          cursor.update(record)
          cursor.continue()
        }
      }
      if (!db.objectStoreNames.contains("cached_students")) {
        db.createObjectStore("cached_students", { keyPath: "id" })
      }
      if (!db.objectStoreNames.contains("cached_attendance")) {
        db.createObjectStore("cached_attendance", { keyPath: "id" })
      }
    }

    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error)
  })
}

export async function savePendingRecord(
  store: string,
  data: Record<string, unknown>,
): Promise<void> {
  const db = await openDB()
  const record: PendingRecord = {
    id: crypto.randomUUID(),
    store,
    data,
    timestamp: Date.now(),
    synced: 0,
  }
  const tx = db.transaction("pending_sync", "readwrite")
  tx.objectStore("pending_sync").add(record)
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve()
    tx.onerror = () => reject(tx.error)
  })
}

export async function getPendingRecords(): Promise<PendingRecord[]> {
  const db = await openDB()
  const tx = db.transaction("pending_sync", "readonly")
  const index = tx.objectStore("pending_sync").index("by_synced")
  const request = index.getAll(0)
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error)
  })
}

export async function markAsSynced(ids: string[]): Promise<void> {
  const db = await openDB()
  const tx = db.transaction("pending_sync", "readwrite")
  const store = tx.objectStore("pending_sync")
  for (const id of ids) {
    const req = store.get(id)
    req.onsuccess = () => {
      const record = req.result
      if (record) {
        record.synced = 1
        store.put(record)
      }
    }
  }
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve()
    tx.onerror = () => reject(tx.error)
  })
}

export async function getPendingCount(): Promise<number> {
  try {
    const records = await getPendingRecords()
    return records.length
  } catch {
    return 0
  }
}

export async function cacheStudents(
  students: Record<string, unknown>[],
): Promise<void> {
  const db = await openDB()
  const tx = db.transaction("cached_students", "readwrite")
  const store = tx.objectStore("cached_students")
  store.clear()
  for (const s of students) {
    store.add(s)
  }
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve()
    tx.onerror = () => reject(tx.error)
  })
}

export async function getCachedStudents(): Promise<Record<string, unknown>[]> {
  const db = await openDB()
  const tx = db.transaction("cached_students", "readonly")
  const request = tx.objectStore("cached_students").getAll()
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error)
  })
}
