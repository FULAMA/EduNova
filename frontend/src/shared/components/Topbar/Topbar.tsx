import { Icon } from '../Icon'
import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'

import { useCurrentUser } from '../../../features/auth/components/useCurrentUser'
import { logout } from '../../../features/auth/services/auth.service'

import './Topbar.css'

type TopbarProps = {
  pageTitle?: string
  onMenuOpen?: () => void
  onSearch?: () => void
  isMenuOpen?: boolean
  platformName?: string
}

export function Topbar({ pageTitle = 'Espace de gestion', onMenuOpen, onSearch, isMenuOpen = false, platformName = 'EduNova' }: TopbarProps) {
  const user = useCurrentUser()
  const navigate = useNavigate()
  const location = useLocation()
  const [isAccountMenuOpen, setIsAccountMenuOpen] = useState(false)
  const menuRef = useRef<HTMLDivElement>(null)

  async function signOut() {
    setIsAccountMenuOpen(false)
    await logout()
    navigate('/login', { replace: true })
  }

  // Fermer le menu si on clique à l'extérieur
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setIsAccountMenuOpen(false)
      }
    }

    function handleGlobalKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape' || ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k')) {
        setIsAccountMenuOpen(false)
      }
    }
    if (isAccountMenuOpen) {
      document.addEventListener('mousedown', handleClickOutside)
      document.addEventListener('keydown', handleGlobalKeyDown)
    }

    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', handleGlobalKeyDown)
    }
  }, [isAccountMenuOpen])

  function toggleAccountMenu() {
    setIsAccountMenuOpen((open) => !open)
  }

  function handleKeyDown(event: React.KeyboardEvent) {
    if (event.key === 'Escape') {
      setIsAccountMenuOpen(false)
    }
  }

  function getInitials(email: string): string {
    const parts = email.split('@')[0].split(/[._\-\s]+/u).filter(Boolean)
    return parts.slice(0, 2).map((part) => Array.from(part)[0] ?? '').join('').toLocaleUpperCase() || 'U'
  }

  function getRoleLabel(role: string): string {
    const roleLabels: Record<string, string> = {
      ADMIN: 'Administrateur',
      DIRECTION: 'Direction',
      ACCOUNTANT: 'Comptable',
      CASHIER: 'Caissier',
      STUDENT: 'Élève',
      PARENT: 'Parent',
      PROF: 'Enseignant',
      TEACHER: 'Enseignant',
    }
    return roleLabels[role] || role
  }

  return (
    <header className="topbar">
      <div className="topbar__leading">
        <button
          type="button"
          id="topbar-menu-button"
          className="topbar__menu"
          aria-label="Ouvrir la navigation"
          aria-expanded={isMenuOpen}
          aria-controls="app-sidebar"
          onClick={onMenuOpen}
        >
          <span className="topbar__menu-bar" aria-hidden="true" />
          <span className="topbar__menu-bar" aria-hidden="true" />
          <span className="topbar__menu-bar" aria-hidden="true" />
        </button>

        <nav className="topbar__context" aria-label="Fil d’Ariane">
          <Link to="/app">Espace de gestion</Link>
          <span className="topbar__separator" aria-hidden="true">/</span>
          <span aria-current="page">{pageTitle}</span>
        </nav>
      </div>

      <div className="topbar__actions" ref={menuRef}>
        {onSearch && (
          <button type="button" className="topbar__search" onClick={() => { setIsAccountMenuOpen(false); onSearch() }}
            aria-label="Rechercher une action ou un espace" aria-keyshortcuts="Control+K Meta+K">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor"
              strokeWidth="1.8" strokeLinecap="round" aria-hidden="true">
              <circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 5 5" />
            </svg>
            <span>Rechercher</span><kbd>Ctrl / ⌘ K</kbd>
          </button>
        )}
        <button type="button" className="topbar__help" onClick={() => navigate('/app/guide', { state: { from: location.pathname } })} aria-label={'Ouvrir le guide d’utilisation ' + platformName} title="Guide d’utilisation" data-tour-target="help">
          <Icon name="help" size={17} /><span className="topbar__help-label">Aide</span>
        </button>
        <button
          type="button"
          className="topbar__user"
          aria-label={"Compte de " + user.email}
          data-tour-target="account"
          aria-expanded={isAccountMenuOpen}
          aria-controls="topbar-account-menu"
          onClick={toggleAccountMenu}
          onKeyDown={handleKeyDown}
        >
          <span className="topbar__avatar" aria-hidden="true">
            {getInitials(user.email)}
          </span>

          <span className="topbar__user-info">
            <strong className="topbar__user-email">{user.email}</strong>
            <small className="topbar__user-role">{getRoleLabel(user.role)}</small>
          </span>
        </button>

        {isAccountMenuOpen ? (
          <div className="topbar__account-menu" id="topbar-account-menu">
            <div className="topbar__account-menu-header">
              <span className="topbar__account-menu-avatar" aria-hidden="true">
                {getInitials(user.email)}
              </span>
              <div>
                <strong className="topbar__account-menu-email">{user.email}</strong>
                <small className="topbar__account-menu-role">
                  {getRoleLabel(user.role)}
                </small>
              </div>
            </div>

            <div className="topbar__account-menu-divider" />

            <div className="topbar__account-menu-items">
              <div className="topbar__account-menu-item">
                <span className="topbar__account-menu-item-label">Statut</span>
                <span className={`topbar__account-menu-item-value ${
                  user.is_active ? 'topbar__account-menu-item-value--active' : 'topbar__account-menu-item-value--inactive'
                }`}>
                  {user.is_active ? 'Actif' : 'Inactif'}
                </span>
              </div>

              <div className="topbar__account-menu-item">
                <span className="topbar__account-menu-item-label">2FA</span>
                <span className={`topbar__account-menu-item-value ${
                  user.two_factor_enabled
                    ? 'topbar__account-menu-item-value--enabled'
                    : 'topbar__account-menu-item-value--disabled'
                }`}>
                  {user.two_factor_enabled ? 'Activé' : 'Désactivé'}
                </span>
              </div>
            </div>

            <div className="topbar__account-menu-divider" />

            <button
              type="button"
              className="topbar__account-menu-signout"
              onClick={signOut}
            >
              Se déconnecter
            </button>
          </div>
        ) : null}
      </div>
    </header>
  )
}

export default Topbar
