export type AuthSession = {
  accessToken: string
  refreshToken: string
  email: string
  tenantId: string
}

export const SESSION_EXPIRED_EVENT = 'edunova:session-expired'

const SESSION_KEY = 'edunova.auth.session'
const CACHED_USER_KEY = 'edunova.auth.cached-user'

export type CachedAuthenticatedUser = {
  id: string
  email: string
  role: string
  is_active: boolean
  two_factor_enabled: boolean
  tenantId: string
}

export function saveCachedUser(user: Omit<CachedAuthenticatedUser, 'tenantId'>, tenantId: string): void {
  sessionStorage.setItem(CACHED_USER_KEY, JSON.stringify({ ...user, tenantId }))
}

export function getCachedUser(tenantId: string, email: string): CachedAuthenticatedUser | null {
  const raw = sessionStorage.getItem(CACHED_USER_KEY)
  if (!raw) return null
  try {
    const cached = JSON.parse(raw) as Partial<CachedAuthenticatedUser>
    if (cached.tenantId !== tenantId || cached.email !== email || typeof cached.id !== 'string'
      || typeof cached.role !== 'string' || cached.is_active !== true
      || typeof cached.two_factor_enabled !== 'boolean') return null
    return cached as CachedAuthenticatedUser
  } catch {
    return null
  }
}

export function clearCachedUser(): void {
  sessionStorage.removeItem(CACHED_USER_KEY)
}

export function saveSession(session: AuthSession): void {
  sessionStorage.setItem(SESSION_KEY, JSON.stringify(session))
}

export function getSession(): AuthSession | null {
  const rawSession = sessionStorage.getItem(SESSION_KEY)

  if (!rawSession) {
    return null
  }

  try {
    const session = JSON.parse(rawSession) as Partial<AuthSession>

    if (
      typeof session.accessToken !== 'string' ||
      typeof session.refreshToken !== 'string' ||
      typeof session.email !== 'string' ||
      typeof session.tenantId !== 'string'
    ) {
      return null
    }

    return session as AuthSession
  } catch {
    return null
  }
}

export function clearSession(): void {
  sessionStorage.removeItem(SESSION_KEY)
  clearCachedUser()
}
