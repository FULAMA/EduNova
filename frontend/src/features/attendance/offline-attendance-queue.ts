import type { BulkAttendanceInput, AttendanceRosterEntry } from './attendance.service'

export type OfflineBatchState = 'PENDING' | 'CONFLICT' | 'FAILED'
export type OfflineAttendanceBatch = {
  id: string; userId: string; state: OfflineBatchState; createdAt: string
  payload: BulkAttendanceInput; lastError?: string
}
export type OfflineAttendanceContext = {
  students: Array<{ id: string; firstName: string; lastName: string; email: null; status: 'active' }>
  classes: Array<{ id: string; name: string; active: boolean }>
  years: Array<{ id: string; label: string; start_date: string; end_date: string; status: 'DRAFT' | 'ACTIVE' | 'CLOSED' }>
  periods: Array<{ id: string; name: string; start_date: string; end_date: string; academic_year_id?: string | null }>
}

type StoredEncrypted = { id: string; userId: string; state?: OfflineBatchState; createdAt?: string; updatedAt?: string; iv: ArrayBuffer; ciphertext: ArrayBuffer; lastError?: string }
type StoredKey = { userId: string; key: CryptoKey }

const DB_NAME = 'edunova-offline-v1'
const DB_VERSION = 1
const encoder = new TextEncoder()
const decoder = new TextDecoder()

function openDatabase(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION)
    request.onupgradeneeded = () => {
      const db = request.result
      const keys = db.objectStoreNames.contains('keys') ? request.transaction!.objectStore('keys') : db.createObjectStore('keys', { keyPath: 'userId' })
      void keys
      const batches = db.objectStoreNames.contains('batches') ? request.transaction!.objectStore('batches') : db.createObjectStore('batches', { keyPath: 'id' })
      if (!batches.indexNames.contains('userId')) batches.createIndex('userId', 'userId', { unique: false })
      const cache = db.objectStoreNames.contains('cache') ? request.transaction!.objectStore('cache') : db.createObjectStore('cache', { keyPath: 'id' })
      if (!cache.indexNames.contains('userId')) cache.createIndex('userId', 'userId', { unique: false })
    }
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error || new Error('IndexedDB indisponible.'))
  })
}

async function getKey(db: IDBDatabase, userId: string): Promise<CryptoKey> {
  const existing = await new Promise<StoredKey | undefined>((resolve, reject) => {
    const request = db.transaction('keys', 'readonly').objectStore('keys').get(userId)
    request.onsuccess = () => resolve(request.result as StoredKey | undefined)
    request.onerror = () => reject(request.error)
  })
  if (existing?.key) return existing.key
  const key = await crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt'])
  await new Promise<void>((resolve, reject) => {
    const transaction = db.transaction('keys', 'readwrite')
    transaction.objectStore('keys').put({ userId, key } satisfies StoredKey)
    transaction.oncomplete = () => resolve()
    transaction.onerror = () => reject(transaction.error)
  })
  return key
}

async function encrypt(db: IDBDatabase, userId: string, value: unknown) {
  const key = await getKey(db, userId)
  const iv = crypto.getRandomValues(new Uint8Array(12))
  const ciphertext = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, encoder.encode(JSON.stringify(value)))
  return { iv: iv.buffer, ciphertext }
}

async function decrypt<T>(db: IDBDatabase, userId: string, record: StoredEncrypted): Promise<T> {
  const key = await getKey(db, userId)
  const plaintext = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: new Uint8Array(record.iv) }, key, record.ciphertext)
  return JSON.parse(decoder.decode(plaintext)) as T
}

export async function enqueueOfflineAttendance(userId: string, payload: BulkAttendanceInput): Promise<string> {
  if (!userId || !globalThis.crypto?.subtle || !globalThis.indexedDB) throw new Error('Stockage hors ligne sécurisé indisponible sur cet appareil.')
  const db = await openDatabase()
  const id = crypto.randomUUID()
  const encrypted = await encrypt(db, userId, payload)
  await new Promise<void>((resolve, reject) => {
    const transaction = db.transaction('batches', 'readwrite')
    transaction.objectStore('batches').add({ id, userId, state: 'PENDING', createdAt: new Date().toISOString(), ...encrypted } satisfies StoredEncrypted)
    transaction.oncomplete = () => resolve()
    transaction.onerror = () => reject(transaction.error)
  })
  db.close()
  return id
}

export async function listOfflineAttendance(userId: string): Promise<OfflineAttendanceBatch[]> {
  const db = await openDatabase()
  const records = await new Promise<StoredEncrypted[]>((resolve, reject) => {
    const request = db.transaction('batches', 'readonly').objectStore('batches').index('userId').getAll(userId)
    request.onsuccess = () => resolve(request.result as StoredEncrypted[])
    request.onerror = () => reject(request.error)
  })
  const batches: OfflineAttendanceBatch[] = []
  for (const record of records) {
    try {
      batches.push({
        id: record.id, userId, state: record.state || 'PENDING',
        createdAt: record.createdAt || '', payload: await decrypt<BulkAttendanceInput>(db, userId, record),
        lastError: record.lastError,
      })
    } catch {
      batches.push({
        id: record.id, userId, state: 'FAILED', createdAt: record.createdAt || '',
        payload: { academic_class_id: '', academic_year_id: '', academic_period_id: '', attendance_date: '', entries: [] },
        lastError: 'Données locales illisibles. Supprimez ce lot puis refaites le pointage.',
      })
    }
  }
  db.close()
  return batches.sort((a, b) => a.createdAt.localeCompare(b.createdAt))
}

export async function setOfflineAttendanceState(userId: string, id: string, state: OfflineBatchState, lastError?: string) {
  const db = await openDatabase()
  await new Promise<void>((resolve, reject) => {
    const transaction = db.transaction('batches', 'readwrite')
    const store = transaction.objectStore('batches')
    const request = store.get(id)
    request.onsuccess = () => {
      const record = request.result as StoredEncrypted | undefined
      if (!record || record.userId !== userId) return
      store.put({ ...record, state, lastError })
    }
    transaction.oncomplete = () => resolve()
    transaction.onerror = () => reject(transaction.error)
  })
  db.close()
}

export async function removeOfflineAttendance(userId: string, id: string) {
  const db = await openDatabase()
  await new Promise<void>((resolve, reject) => {
    const transaction = db.transaction('batches', 'readwrite')
    const store = transaction.objectStore('batches')
    const request = store.get(id)
    request.onsuccess = () => {
      const record = request.result as StoredEncrypted | undefined
      if (record?.userId === userId) store.delete(id)
    }
    transaction.oncomplete = () => resolve()
    transaction.onerror = () => reject(transaction.error)
  })
  db.close()
}

async function saveCache(userId: string, id: string, value: unknown) {
  const db = await openDatabase()
  const encrypted = await encrypt(db, userId, value)
  await new Promise<void>((resolve, reject) => {
    const transaction = db.transaction('cache', 'readwrite')
    transaction.objectStore('cache').put({ id, userId, updatedAt: new Date().toISOString(), ...encrypted } satisfies StoredEncrypted)
    transaction.oncomplete = () => resolve()
    transaction.onerror = () => reject(transaction.error)
  })
  db.close()
}

async function loadCache<T>(userId: string, id: string): Promise<T | null> {
  const db = await openDatabase()
  const record = await new Promise<StoredEncrypted | undefined>((resolve, reject) => {
    const request = db.transaction('cache', 'readonly').objectStore('cache').get(id)
    request.onsuccess = () => resolve(request.result as StoredEncrypted | undefined)
    request.onerror = () => reject(request.error)
  })
  if (!record || record.userId !== userId) { db.close(); return null }
  try {
    const value = await decrypt<T>(db, userId, record)
    db.close()
    return value
  } catch {
    db.close()
    return null
  }
}

export function saveOfflineAttendanceContext(userId: string, context: OfflineAttendanceContext) {
  return saveCache(userId, `context:${userId}`, context)
}

export function loadOfflineAttendanceContext(userId: string) {
  return loadCache<OfflineAttendanceContext>(userId, `context:${userId}`)
}

function rosterKey(userId: string, classId: string, periodId: string, date: string) {
  return `roster:${userId}:${classId}:${periodId}:${date}`
}

export async function saveOfflineAttendanceRoster(userId: string, classId: string, periodId: string, date: string, roster: AttendanceRosterEntry[]) {
  await saveCache(userId, rosterKey(userId, classId, periodId, date), roster)
  await saveCache(userId, `roster-base:${userId}:${classId}:${periodId}`,
    roster.map((entry) => ({ ...entry, status: null, justified: false })))
}

export async function loadOfflineAttendanceRoster(userId: string, classId: string, periodId: string, date: string) {
  const exact = await loadCache<AttendanceRosterEntry[]>(userId, rosterKey(userId, classId, periodId, date))
  if (exact) return exact
  const base = await loadCache<AttendanceRosterEntry[]>(userId, `roster-base:${userId}:${classId}:${periodId}`)
  return base?.map((entry) => ({ ...entry, status: null, justified: false })) || null
}

export async function clearAllOfflineAttendance() {
  if (!globalThis.indexedDB) return
  const db = await openDatabase()
  await new Promise<void>((resolve, reject) => {
    const transaction = db.transaction(['keys', 'batches', 'cache'], 'readwrite')
    transaction.objectStore('keys').clear()
    transaction.objectStore('batches').clear()
    transaction.objectStore('cache').clear()
    transaction.oncomplete = () => resolve()
    transaction.onerror = () => reject(transaction.error)
  })
  db.close()
}
