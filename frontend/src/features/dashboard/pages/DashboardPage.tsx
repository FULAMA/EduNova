import { useEffect, useState } from 'react'
import { ApiError } from '../../../shared/api/client'
import { formatMoney } from '../../../shared/utils/format'
import {
  getCurrentUser,
  getSession,
  linkGoogleIdentity,
  type AuthenticatedUser,
} from '../../auth/services/auth.service'
import { GoogleLoginButton } from '../../auth/components/GoogleLoginButton'
import { useSchoolBranding } from '../../setup/school-branding'
import { DashboardAttention } from '../components/DashboardAttention'
import { ClassSituationExplorer } from '../components/ClassSituationExplorer'
import { DashboardHeader } from '../components/DashboardHeader/DashboardHeader'
import { QuickActions } from '../components/QuickActions/QuickActions'
import { StatCard } from '../components/StatCard/StatCard'
import { DashboardResourceState } from '../components/DashboardResourceState/DashboardResourceState'
import { getDirectionDashboard } from '../services/dashboard.service'
import type { DashboardMetric, DirectionDashboardData } from '../types/dashboard.types'

import './DashboardPage.css'

function messageForError(reason: unknown): string {
  if (reason instanceof ApiError && reason.status === 401) {
    return 'Votre session a expiré. Veuillez vous reconnecter.'
  }

  return 'Impossible de charger votre espace pour le moment.'
}

function roleLabel(role: string): string {
  if (role === 'ADMIN') return 'Administrateur'
  if (role === 'DIRECTION') return 'Direction'
  return role
}

function DashboardPage() {
  const { branding } = useSchoolBranding()
  const session = getSession()
  const hasSession = session !== null

  const [user, setUser] = useState<AuthenticatedUser>()
  const [isLoadingUser, setIsLoadingUser] = useState(hasSession)
  const [userError, setUserError] = useState<string | null>(null)
  const [linkMessage, setLinkMessage] = useState<string | null>(null)
  const [linkPassword, setLinkPassword] = useState('')
  const [linkTotpCode, setLinkTotpCode] = useState('')

  // Metrics state from GET /dashboard/direction
  const [dashboardData, setDashboardData] = useState<DirectionDashboardData | null>(null)
  const [metricsStatus, setMetricsStatus] = useState<'loading' | 'success' | 'error'>(
    hasSession ? 'loading' : 'error',
  )
  const [metricsError, setMetricsError] = useState<string | null>(
    hasSession ? null : 'Session requise pour charger les indicateurs.',
  )

  const [requestVersion, setRequestVersion] = useState(0)

  // Fetch session / user
  useEffect(() => {
    let active = true
    const currentSession = getSession()

    if (!currentSession) {
      return () => {
        active = false
      }
    }

    void getCurrentUser(currentSession.accessToken)
      .then((currentUser) => {
        if (active) {
          setUser(currentUser)
          setUserError(null)
        }
      })
      .catch((reason: unknown) => {
        if (active) setUserError(messageForError(reason))
      })
      .finally(() => {
        if (active) setIsLoadingUser(false)
      })

    return () => {
      active = false
    }
  }, [requestVersion])

  // Fetch real Direction Dashboard contract from API
  useEffect(() => {
    let active = true
    const currentSession = getSession()

    if (!currentSession) {
      return () => {
        active = false
      }
    }

    getDirectionDashboard()
      .then((data) => {
        if (!active) return
        setDashboardData(data)
        setMetricsStatus('success')
        setMetricsError(null)
      })
      .catch((reason: unknown) => {
        if (!active) return
        setDashboardData(null)
        setMetricsStatus('error')
        if (reason instanceof ApiError && reason.status === 401) {
          setMetricsError('Session expirée lors du chargement des indicateurs.')
        } else {
          setMetricsError('Impossible de charger les indicateurs de pilotage de l’établissement.')
        }
      })

    return () => {
      active = false
    }
  }, [requestVersion])

  const effectiveLoading = hasSession && isLoadingUser
  const effectiveError =
    userError ??
    (!hasSession
      ? 'Votre session est indisponible. Veuillez vous reconnecter.'
      : null)

  async function handleGoogleLink(idToken: string, nonce: string) {
    setLinkMessage(null)
    if (!linkPassword) {
      setLinkMessage('Saisissez votre mot de passe EduNova pour confirmer la liaison.')
      return
    }
    if (user?.two_factor_enabled && !/^\d{6}$/.test(linkTotpCode)) {
      setLinkMessage('Saisissez votre code de vérification à deux facteurs.')
      return
    }
    try {
      await linkGoogleIdentity(idToken, nonce, linkPassword, linkTotpCode || undefined)
      setLinkMessage('Votre identité Google est maintenant liée à ce compte.')
    } catch (reason: unknown) {
      if (reason instanceof ApiError && reason.status === 409) {
        setLinkMessage('Cette identité Google est déjà liée à un autre compte.')
      } else if (reason instanceof ApiError && reason.status === 401) {
        setLinkMessage('La confirmation EduNova a échoué. Vérifiez le mot de passe et le code 2FA.')
      } else {
        setLinkMessage('La liaison Google n’a pas pu être effectuée.')
      }
    }
  }

  function retryMetrics() {
    setDashboardData(null)
    setMetricsStatus('loading')
    setMetricsError(null)
    setRequestVersion((v) => v + 1)
  }

  function retryAll() {
    setDashboardData(null)
    setIsLoadingUser(true)
    setMetricsStatus('loading')
    setMetricsError(null)
    setRequestVersion((v) => v + 1)
  }

  // Build stat cards from real direction dashboard contract
  const cards: DashboardMetric[] = []
  const academicAvailable = dashboardData?.academic_available !== false
  const financeAvailable = dashboardData?.finance_available !== false

  if (dashboardData && academicAvailable && dashboardData.active_students !== null) {
    cards.push({
      icon: 'students',
      label: 'Élèves actifs',
      value: String(dashboardData.active_students),
      description: `${dashboardData.active_students} élève${dashboardData.active_students > 1 ? 's' : ''} actif${dashboardData.active_students > 1 ? 's' : ''} dans l’établissement`,
    })

    cards.push({
      icon: 'classes',
      label: 'Classes avec effectifs',
      value: String(dashboardData.headcount_by_class.length),
      description: `${dashboardData.headcount_by_class.length} classe${dashboardData.headcount_by_class.length > 1 ? 's' : ''} avec affectations actives`,
    })

  }

  if (dashboardData && financeAvailable) {
    // Recovery rates per currency (USD & CDF separated per Decision 19 & 23)
    for (const rate of dashboardData.recovery_rates) {
      const remaining = dashboardData.remaining_amounts.find((r) => r.currency === rate.currency)
      const formattedRemaining = remaining ? formatMoney(String(remaining.amount), rate.currency) : ''
      cards.push({
        icon: 'finance',
        label: `Recouvrement (${rate.currency})`,
        value: rate.rate_percent !== null ? `${rate.rate_percent} %` : '—',
        description: `Solde restant : ${formattedRemaining || formatMoney('0', rate.currency)}`,
      })
    }

    // If no recovery rates exist yet, show a default monetary indicator
    if (dashboardData.recovery_rates.length === 0) {
      cards.push({
        icon: 'finance',
        label: 'Situation financière',
        value: '—',
        description: 'Aucun frais enregistré pour le moment',
      })
    }
  }

  const coverage = dashboardData && dashboardData.active_students !== null &&
    dashboardData.insights?.unassigned_students != null
    ? {
      assigned: dashboardData.active_students - dashboardData.insights.unassigned_students,
      total: dashboardData.active_students,
    }
    : null
  const headerState = metricsStatus === 'loading' ? 'loading' : metricsStatus === 'error' ? 'error'
    : !academicAvailable || !financeAvailable || !dashboardData?.insights ||
      dashboardData.insights.overdue_charges === null || dashboardData.insights.unassigned_students === null
      ? 'partial' : 'complete'

  return (
    <section className="dashboard-page">
      <DashboardHeader
        title="Tableau de bord de pilotage"
        description="Suivez les effectifs, les finances et les points qui demandent votre attention."
        branding={branding}
        academicYear={dashboardData?.academic_year_label}
        asOfDate={dashboardData?.insights?.as_of_date}
        coverage={coverage}
        state={headerState}
      />

      {effectiveLoading ? (
        <div className="dashboard-page__account" role="status" aria-busy="true">
          Chargement de votre session...
        </div>
      ) : effectiveError ? (
        <div className="dashboard-page__account dashboard-page__account--error" role="alert">
          <strong>Espace indisponible</strong>
          <p>{effectiveError}</p>
          <button
            type="button"
            className="dashboard-page__retry"
            onClick={retryAll}
          >
            Réessayer
          </button>
        </div>
      ) : user ? (
        <>
          {/* Business KPI Metrics Grid */}
          <section className="dashboard-page__section" aria-labelledby="dashboard-metrics-title">
            <h2 id="dashboard-metrics-title" className="dashboard-page__section-title">
              Indicateurs clés
            </h2>

            <DashboardResourceState
              status={metricsStatus === 'loading' ? 'loading' : metricsStatus === 'error' ? 'error' : 'success'}
              error={metricsError}
              loadingLabel="Chargement des indicateurs réels de l’établissement…"
              errorTitle="Indicateurs indisponibles"
              onRetry={retryMetrics}
            >
              {dashboardData && (!academicAvailable || !financeAvailable) && (
                <div className="dashboard-page__source-notice" role="status">
                  <strong>Sources temporairement indisponibles</strong>
                  {!academicAvailable && <p>Scolarité indisponible. Les effectifs ne peuvent pas être affichés.</p>}
                  {!financeAvailable && <p>Finances indisponibles. Les montants ne peuvent pas être affichés.</p>}
                  <button type="button" className="dashboard-page__retry" onClick={retryMetrics}>Réessayer</button>
                </div>
              )}
              <div className="dashboard-page__metrics" data-testid="dashboard-metrics-grid">
                {cards.map((metric) => (
                  <StatCard key={metric.label} metric={metric} />
                ))}
              </div>
            </DashboardResourceState>
          </section>

          {dashboardData && <DashboardAttention data={dashboardData} role={user.role} />}
          {dashboardData && <ClassSituationExplorer data={dashboardData} role={user.role} />}
          <QuickActions role={user.role} />

          {/* Detailed breakdowns: Headcounts and Financials by Class */}
          {dashboardData ? (
            <details className="dashboard-page__details">
              <summary>Tableaux détaillés par classe</summary>
              <section className="dashboard-page__grid-2" aria-label="Détails opérationnels">
              {/* Class Headcounts */}
              <div className="dashboard-page__panel">
                <div className="dashboard-page__panel-header">
                  <h3 className="dashboard-page__panel-title">Effectifs par classe</h3>
                  {dashboardData.headcount_by_class.length > 0 ? (
                    <span className="dashboard-page__panel-count">
                      {dashboardData.headcount_by_class.length} classe{dashboardData.headcount_by_class.length > 1 ? 's' : ''}
                    </span>
                  ) : null}
                </div>
                {!academicAvailable ? (
                  <p className="dashboard-page__empty-state">Les effectifs sont temporairement indisponibles.</p>
                ) : dashboardData.headcount_by_class.length === 0 ? (
                  <p className="dashboard-page__empty-state">
                    Aucune classe avec élèves actifs pour le moment.
                  </p>
                ) : (
                  <div className="dashboard-page__table-scroll">
                    <table className="dashboard-page__table">
                      <thead>
                        <tr>
                          <th scope="col">Classe</th>
                          <th scope="col">Élèves actifs</th>
                        </tr>
                      </thead>
                      <tbody>
                        {dashboardData.headcount_by_class.map((item) => (
                          <tr key={item.class_id}>
                            <td className="dashboard-page__table-primary">{item.class_name}</td>
                            <td>{item.active_students}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              {/* Financial situation by class */}
              <div className="dashboard-page__panel">
                <div className="dashboard-page__panel-header">
                  <h3 className="dashboard-page__panel-title">Situation financière par classe</h3>
                  {dashboardData.financial_by_class.length > 0 ? (
                    <span className="dashboard-page__panel-count">
                      {dashboardData.financial_by_class.length} groupe{dashboardData.financial_by_class.length > 1 ? 's' : ''}
                    </span>
                  ) : null}
                </div>
                <p>Les montants couvrent les frais enregistrés, toutes dates confondues. Le regroupement utilise la classe de l’année de référence.</p>
                {!financeAvailable ? (
                  <p className="dashboard-page__empty-state">Les données financières sont temporairement indisponibles.</p>
                ) : !academicAvailable ? (
                  <p className="dashboard-page__empty-state">Le regroupement par classe est indisponible tant que les données scolaires sont indisponibles.</p>
                ) : dashboardData.financial_by_class.length === 0 ? (
                  <p className="dashboard-page__empty-state">
                    Aucune obligation financière enregistrée par classe.
                  </p>
                ) : (
                  <div className="dashboard-page__table-scroll">
                    <table className="dashboard-page__table">
                      <thead>
                        <tr>
                          <th scope="col">Classe</th>
                          <th scope="col">Attendu</th>
                          <th scope="col">Encaissé</th>
                          <th scope="col">Restant</th>
                        </tr>
                      </thead>
                      <tbody>
                        {dashboardData.financial_by_class.map((item) => (
                          <tr key={item.class_id ?? 'unassigned'}>
                            <td className="dashboard-page__table-primary">{item.class_name}</td>
                            <td>
                              {item.expected.length > 0
                                ? item.expected.map((e) => formatMoney(String(e.amount), e.currency)).join(' / ')
                                : '0,00'}
                            </td>
                            <td>
                              {item.paid.length > 0
                                ? item.paid.map((p) => formatMoney(String(p.amount), p.currency)).join(' / ')
                                : '0,00'}
                            </td>
                            <td>
                              {item.remaining.length > 0
                                ? item.remaining.map((r) => formatMoney(String(r.amount), r.currency)).join(' / ')
                                : '0,00'}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
              </section>
            </details>
          ) : null}

          <details className="dashboard-page__account-settings">
            <summary>Compte et sécurité</summary>
            <section className="dashboard-page__account" aria-labelledby="dashboard-account-title">
            <div className="dashboard-page__account-summary">
              <div className="dashboard-page__account-identity">
                <p className="dashboard-page__eyebrow">Session active</p>
                <h2 id="dashboard-account-title">{roleLabel(user.role)}</h2>
                <p className="dashboard-page__account-email">{user.email}</p>
              </div>
              <dl className="dashboard-page__account-facts">
                <div>
                  <dt>Compte</dt>
                  <dd>
                    <span className={`dashboard-page__status-pill ${user.is_active ? 'dashboard-page__status-pill--ok' : 'dashboard-page__status-pill--off'}`}>
                      {user.is_active ? 'Actif' : 'Inactif'}
                    </span>
                  </dd>
                </div>
                <div>
                  <dt>Deux facteurs</dt>
                  <dd>
                    <span className={`dashboard-page__status-pill ${user.two_factor_enabled ? 'dashboard-page__status-pill--ok' : 'dashboard-page__status-pill--muted'}`}>
                      {user.two_factor_enabled ? 'Activés' : 'Non activés'}
                    </span>
                  </dd>
                </div>
              </dl>
            </div>
            <div className="dashboard-page__google-link">
              <p className="dashboard-page__google-link-desc">
                Liaison de compte Google. Confirmez votre mot de passe EduNova
                {user.two_factor_enabled ? ' et votre code 2FA' : ''}.
              </p>
              <div className="dashboard-page__google-fields">
                <label className="dashboard-page__field">
                  <span>Mot de passe EduNova</span>
                  <input
                    type="password"
                    autoComplete="current-password"
                    value={linkPassword}
                    onChange={(event) => setLinkPassword(event.target.value)}
                  />
                </label>
                {user.two_factor_enabled ? (
                  <label className="dashboard-page__field">
                    <span>Code 2FA</span>
                    <input
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      value={linkTotpCode}
                      onChange={(event) => setLinkTotpCode(event.target.value)}
                    />
                  </label>
                ) : null}
                <GoogleLoginButton onCredential={handleGoogleLink} />
                {linkMessage ? (
                  <p className="dashboard-page__link-status" role="status">
                    {linkMessage}
                  </p>
                ) : null}
              </div>
            </div>
            </section>
          </details>
        </>
      ) : null}
    </section>
  )
}

export default DashboardPage
