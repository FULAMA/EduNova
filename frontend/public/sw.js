const CACHE_NAME = 'edunova-static-v3'
const CACHE_PREFIX = 'edunova-static-'
const APP_SHELL = '/index.html'
const API_CACHE = 'edunova-api-v1'
const STATIC_ASSETS = [
  '/',
  APP_SHELL,
  '/manifest.webmanifest',
  '/favicon.svg',
  '/icons/edunova-192.svg',
  '/icons/edunova-512.svg',
]

// IndexedDB for offline queue
const DB_NAME = 'edunova-sw-queue'
const DB_VERSION = 1

function openSWDB() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VERSION)
    req.onupgradeneeded = () => {
      const db = req.result
      if (!db.objectStoreNames.contains('failed_requests')) {
        db.createObjectStore('failed_requests', { autoIncrement: true })
      }
    }
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error)
  })
}

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME)
    const shellResponse = await fetch(APP_SHELL)
    if (shellResponse.ok) {
      const html = await shellResponse.clone().text()
      await cache.put(APP_SHELL, shellResponse)
      const assets = [...html.matchAll(/(?:src|href)="(\/assets\/[^\"]+)"/g)]
        .map((match) => match[1])
      await cache.addAll([...STATIC_ASSETS.filter((path) => path !== APP_SHELL), ...assets])
    } else {
      await cache.addAll(STATIC_ASSETS)
    }
    await self.skipWaiting()
  })())
})

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(
      keys.filter((key) => (key.startsWith(CACHE_PREFIX) && key !== CACHE_NAME) || (key.startsWith('edunova-api-') && key !== API_CACHE))
        .map((key) => caches.delete(key)),
    )),
  )
  self.clients.claim()
})

self.addEventListener('fetch', (event) => {
  const request = event.request
  const url = new URL(request.url)

  // Skip non-GET cross-origin requests
  if (url.origin !== self.location.origin) return

  // API requests: network-first with cache fallback for GET
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/sync/') || url.pathname.startsWith('/platform/') || url.pathname.startsWith('/students/') || url.pathname.startsWith('/certificates/')) {
    if (request.method === 'GET') {
      event.respondWith(
        fetch(request)
          .then(async (response) => {
            if (response.ok) {
              const cache = await caches.open(API_CACHE)
              await cache.put(request, response.clone())
            }
            return response
          })
          .catch(async () => {
            const cached = await caches.match(request)
            if (cached) return cached
            return new Response(JSON.stringify({ error: 'offline', message: 'Contenu non disponible hors-ligne' }), {
              status: 503,
              headers: { 'Content-Type': 'application/json' },
            })
          })
      )
      return
    }

    // Non-GET API: try network, queue if offline
    if (request.method === 'POST' || request.method === 'PUT') {
      event.respondWith(
        fetch(request.clone()).catch(async () => {
          // Queue for later sync
          try {
            const body = await request.clone().text()
            const db = await openSWDB()
            const tx = db.transaction('failed_requests', 'readwrite')
            tx.objectStore('failed_requests').add({
              url: request.url,
              method: request.method,
              headers: Object.fromEntries(request.headers.entries()),
              body,
              timestamp: Date.now(),
            })
          } catch (e) {
            // Silently fail queue
          }
          return new Response(JSON.stringify({ queued: true, message: 'Enregistré pour synchronisation' }), {
            status: 202,
            headers: { 'Content-Type': 'application/json' },
          })
        })
      )
      return
    }
    return
  }

  // Navigation: network-first with app shell fallback
  if (request.method !== 'GET') return

  if (request.mode === 'navigate') {
    event.respondWith(fetch(request).catch(async () => {
      const shell = await caches.match(APP_SHELL)
      return shell || Response.error()
    }))
    return
  }

  // Static assets: cache-first
  if (url.pathname.startsWith('/assets/')) {
    event.respondWith(
      caches.open(CACHE_NAME).then(async (cache) => {
        const cached = await cache.match(request)
        if (cached) return cached
        const response = await fetch(request)
        if (response.ok) await cache.put(request, response.clone())
        return response
      }),
    )
    return
  }
})

// Background sync support
self.addEventListener('sync', (event) => {
  if (event.tag === 'edunova-sync') {
    event.waitUntil(replayFailedRequests())
  }
})

async function replayFailedRequests() {
  try {
    const db = await openSWDB()
    const tx = db.transaction('failed_requests', 'readwrite')
    const store = tx.objectStore('failed_requests')
    const allReqs = await new Promise((resolve, reject) => {
      const req = store.getAll()
      req.onsuccess = () => resolve(req.result)
      req.onerror = () => reject(req.error)
    })

    for (const item of allReqs) {
      try {
        await fetch(item.url, {
          method: item.method,
          headers: item.headers,
          body: item.body,
        })
      } catch {
        // Will retry next sync
        return
      }
    }

    // Clear successful
    const clearTx = db.transaction('failed_requests', 'readwrite')
    clearTx.objectStore('failed_requests').clear()
  } catch {
    // Silently fail
  }
}

// Notify clients of online/offline status changes
self.addEventListener('message', (event) => {
  if (event.data === 'SKIP_WAITING') {
    self.skipWaiting()
  }
  if (event.data === 'TRIGGER_SYNC') {
    replayFailedRequests()
  }
})
