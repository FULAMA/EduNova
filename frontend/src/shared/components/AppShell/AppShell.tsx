import { useContext, useEffect, useRef, useState } from 'react'
import { Outlet } from 'react-router-dom'

import { CurrentUserContext } from '../../../features/auth/components/current-user.context'
import { Sidebar } from '../Sidebar/Sidebar'
import { Topbar } from '../Topbar/Topbar'
import { OfflineIndicator } from '../OfflineIndicator/OfflineIndicator'
import { clearSession, SESSION_EXPIRED_EVENT } from '../../../features/auth/services/auth.storage'

import './AppShell.css'

export function AppShell() {
  const user = useContext(CurrentUserContext)
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false)
  const idleTimer = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    const expireAfterIdle = () => {
      clearSession()
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
    }
    const resetIdleTimer = () => {
      if (idleTimer.current) clearTimeout(idleTimer.current)
      idleTimer.current = setTimeout(expireAfterIdle, 60 * 60 * 1000)
    }
    const events: Array<keyof WindowEventMap> = [
      'mousemove',
      'mousedown',
      'keydown',
      'touchstart',
      'scroll',
    ]
    resetIdleTimer()
    events.forEach((event) => window.addEventListener(event, resetIdleTimer, { passive: true }))
    return () => {
      if (idleTimer.current) clearTimeout(idleTimer.current)
      events.forEach((event) => window.removeEventListener(event, resetIdleTimer))
    }
  }, [])

  const openMobileMenu = () => {
    setIsMobileMenuOpen(true)
  }

  const closeMobileMenu = () => {
    setIsMobileMenuOpen(false)
  }

  return (
    <div className="app-shell">
      <Sidebar
        isMobileOpen={isMobileMenuOpen}
        onClose={closeMobileMenu}
        role={user?.role}
      />

      <div className="app-shell__content">
        <Topbar onMenuOpen={openMobileMenu} />

        <OfflineIndicator />

        <main className="app-shell__main">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
