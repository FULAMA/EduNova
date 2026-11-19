"""Wire features #8, #9, #10 into container, dependencies, and app."""
import pathlib

BASE = pathlib.Path(r"f:\EduNova")


def patch(relpath: str, old: str, new: str):
    p = BASE / relpath
    content = p.read_text(encoding="utf-8")
    if old not in content:
        print(f"  SKIP (target not found): {relpath}")
        return False
    content = content.replace(old, new, 1)
    p.write_text(content, encoding="utf-8")
    print(f"  OK: {relpath}")
    return True


def append_before(relpath: str, marker: str, addition: str):
    p = BASE / relpath
    content = p.read_text(encoding="utf-8")
    if marker not in content:
        print(f"  SKIP (marker not found): {relpath}")
        return False
    content = content.replace(marker, addition + marker, 1)
    p.write_text(content, encoding="utf-8")
    print(f"  OK (append before): {relpath}")
    return True


def append_after(relpath: str, marker: str, addition: str):
    p = BASE / relpath
    content = p.read_text(encoding="utf-8")
    if marker not in content:
        print(f"  SKIP (marker not found): {relpath}")
        return False
    content = content.replace(marker, marker + addition, 1)
    p.write_text(content, encoding="utf-8")
    print(f"  OK (append after): {relpath}")
    return True


print("=== Wiring container.py ===")

# Add imports for new features at top of container.py
container_imports = """
from src.platform.application.use_cases.get_platform_dashboard import GetPlatformDashboard
from src.platform.application.use_cases.manage_subscription import ManageSubscription
from src.platform.application.use_cases.suspend_tenant import SuspendTenant
from src.platform.infrastructure.sqlite_subscription_repository import SQLiteSubscriptionRepository
from src.academic.application.use_cases.generate_certificate import GenerateCertificate
from src.academic.application.use_cases.verify_certificate import VerifyCertificate
from src.infrastructure.repositories.sqlite_certificate_repository import SQLiteCertificateRepository
from src.application.sync_service import SyncService
"""

append_after(
    "src/presentation/api/container.py",
    "from src.billing.application.service import BillingService\n",
    container_imports,
)

# Add methods to ApplicationContainer class before the integration services section
container_methods = """
    # =========================================================================
    # FEATURE #9: PLATFORM SAAS COCKPIT
    # =========================================================================

    def _subscription_repository(self) -> SQLiteSubscriptionRepository:
        return SQLiteSubscriptionRepository(self._database)

    def get_platform_dashboard(self) -> GetPlatformDashboard:
        return GetPlatformDashboard(
            self._subscription_repository(),
            self._tenant_repository(),
        )

    def manage_subscription(self) -> ManageSubscription:
        return ManageSubscription(self._subscription_repository())

    def suspend_tenant(self) -> SuspendTenant:
        return SuspendTenant(self._subscription_repository())

    # =========================================================================
    # FEATURE #10: AI CERTIFICATE GENERATOR
    # =========================================================================

    def _certificate_repository(self) -> SQLiteCertificateRepository:
        return SQLiteCertificateRepository(self._database)

    def generate_certificate(self) -> GenerateCertificate:
        return GenerateCertificate(
            self._certificate_repository(),
            self._student_repository(),
            self._ai_pedagogical_service(),
        )

    def verify_certificate(self) -> VerifyCertificate:
        return VerifyCertificate(
            self._certificate_repository(),
            self._student_repository(),
        )

    # =========================================================================
    # FEATURE #8: PWA OFFLINE SYNC
    # =========================================================================

    def sync_service(self) -> SyncService:
        return SyncService(self._database)

"""

append_before(
    "src/presentation/api/container.py",
    "    # =========================================================================\n    # INTEGRATION SERVICES",
    container_methods,
)


print("\n=== Wiring dependencies/__init__.py ===")

# Add imports for new dependency functions
deps_imports = """
from src.platform.application.use_cases.get_platform_dashboard import GetPlatformDashboard
from src.platform.application.use_cases.manage_subscription import ManageSubscription
from src.platform.application.use_cases.suspend_tenant import SuspendTenant
from src.academic.application.use_cases.generate_certificate import GenerateCertificate
from src.academic.application.use_cases.verify_certificate import VerifyCertificate
from src.academic.application.interfaces.certificate_repository import CertificateRepository
from src.application.sync_service import SyncService
"""

deps_functions = """

def get_platform_dashboard_use_case() -> GetPlatformDashboard:
    return get_container().get_platform_dashboard()


def get_manage_subscription_use_case() -> ManageSubscription:
    return get_container().manage_subscription()


def get_suspend_tenant_use_case() -> SuspendTenant:
    return get_container().suspend_tenant()


def get_generate_certificate_use_case() -> GenerateCertificate:
    return get_container().generate_certificate()


def get_verify_certificate_use_case() -> VerifyCertificate:
    return get_container().verify_certificate()


def get_certificate_repository() -> CertificateRepository:
    return get_container()._certificate_repository()


def get_sync_service() -> SyncService:
    return get_container().sync_service()
"""

append_after(
    "src/presentation/api/dependencies/__init__.py",
    "from src.billing.application.service import BillingService\n",
    deps_imports,
)

# Append dependency functions at end of file
p = BASE / "src/presentation/api/dependencies/__init__.py"
content = p.read_text(encoding="utf-8")
content = content.rstrip() + "\n" + deps_functions
p.write_text(content, encoding="utf-8")
print("  OK: appended dependency functions")


print("\n=== Wiring app.py ===")

# Add router imports
app_imports = """from src.presentation.api.routes.platform import router as platform_router
from src.presentation.api.routes.certificates import router as certificates_router
from src.presentation.api.routes.sync import router as sync_router
"""

append_after(
    "src/presentation/api/app.py",
    "from src.presentation.api.routes.ai_pedagogical import router as ai_pedagogical_router\n",
    app_imports,
)

# Add dependency imports
app_dep_imports = """    get_platform_dashboard_use_case,
    get_manage_subscription_use_case,
    get_suspend_tenant_use_case,
    get_generate_certificate_use_case,
    get_verify_certificate_use_case,
    get_certificate_repository,
    get_sync_service,
"""

append_before(
    "src/presentation/api/app.py",
    "    get_list_student_report_cards_use_case,\n",
    app_dep_imports,
)

# Add dependency overrides and router includes
app_wiring = """
    # Feature #9: Platform SaaS Cockpit
    from src.presentation.api.routes.platform import (
        get_platform_dashboard_use_case as _pf_dash,
        get_manage_subscription_use_case as _pf_sub,
        get_suspend_tenant_use_case as _pf_suspend,
    )
    app.dependency_overrides[_pf_dash] = container.get_platform_dashboard
    app.dependency_overrides[_pf_sub] = container.manage_subscription
    app.dependency_overrides[_pf_suspend] = container.suspend_tenant
    app.include_router(platform_router)

    # Feature #10: AI Certificate Generator
    from src.presentation.api.routes.certificates import (
        get_generate_certificate_use_case as _cert_gen,
        get_verify_certificate_use_case as _cert_verify,
        get_certificate_repository as _cert_repo,
    )
    app.dependency_overrides[_cert_gen] = container.generate_certificate
    app.dependency_overrides[_cert_verify] = container.verify_certificate
    app.dependency_overrides[_cert_repo] = container._certificate_repository
    app.include_router(certificates_router)

    # Feature #8: PWA Offline Sync
    from src.presentation.api.routes.sync import get_sync_service as _sync_svc
    app.dependency_overrides[_sync_svc] = container.sync_service
    app.include_router(sync_router)

"""

append_before(
    "src/presentation/api/app.py",
    "    return app",
    app_wiring,
)


print("\n=== Updating enhanced service worker ===")

sw_content = r"""const CACHE_NAME = 'edunova-static-v3'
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
"""

sw_path = BASE / "frontend/public/sw.js"
sw_path.write_text(sw_content, encoding="utf-8")
print("  OK: sw.js enhanced for offline-first")


print("\n=== Ensuring __init__.py for src/application ===")
init_path = BASE / "src/application/__init__.py"
if not init_path.exists():
    init_path.write_text("", encoding="utf-8")
    print("  OK: created src/application/__init__.py")
else:
    print("  SKIP: already exists")


print("\n=== Adding TenantRepository.list_all if missing ===")
tenant_repo_iface = BASE / "src/tenancy/application/interfaces/tenant_repository.py"
content = tenant_repo_iface.read_text(encoding="utf-8")
if "list_all" not in content:
    addition = """
    @abstractmethod
    def list_all(self) -> list:
        \"\"\"Liste tous les tenants.\"\"\"
        ...
"""
    content = content.rstrip() + "\n" + addition
    tenant_repo_iface.write_text(content, encoding="utf-8")
    print("  OK: added list_all to TenantRepository interface")
else:
    print("  SKIP: list_all already exists")


print("\n=== Adding list_all to SQLiteTenantRepository if missing ===")
sqlite_tenant = BASE / "src/tenancy/infrastructure/repositories/sqlite_tenant_repository.py"
content = sqlite_tenant.read_text(encoding="utf-8")
if "list_all" not in content:
    # Find a good insertion point
    addition = """
    def list_all(self) -> list:
        rows = self._database.fetch_all("SELECT * FROM tenants")
        return [self._row_to_tenant(row) for row in rows]
"""
    # Insert before the last method or at end of class
    if "_row_to_tenant" in content:
        content = content.replace("    def _row_to_tenant", addition + "\n    def _row_to_tenant", 1)
    else:
        content = content.rstrip() + "\n" + addition
    sqlite_tenant.write_text(content, encoding="utf-8")
    print("  OK: added list_all to SQLiteTenantRepository")
else:
    print("  SKIP: list_all already exists")


print("\n=== ALL WIRING DONE ===")
