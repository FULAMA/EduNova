import { useCallback, useEffect, useState } from 'react'

import { ApiError } from '../../../../shared/api/client'
import { formatMoney } from '../../../../shared/utils/format'
import '../../../finance/FinancePage.css'
import '../../../../shared/styles/portals.css'
import './StudentPortalPage.css'
import PublishedAnnouncements from '../../../communications/PublishedAnnouncements'
import { PortalDocumentRequests } from '../../components/PortalDocumentRequests'
import {
  getMyAcademicPeriods,
  getMyAcademicRecord,
  getMyAttendance,
  getMyReportCards,
  downloadMyReportCardPdf,
  getMyStudentProfile,
  getMyStudentBillingSummary,
  type StudentAcademicPeriod,
  type StudentAcademicRecord,
  type StudentAttendanceResponse,
  type StudentReportCard,
  type StudentPortalProfile,
  type StudentBillingItem,
} from '../../services/student-portal.service'

function errorMessage(reason: unknown): string {
  if (reason instanceof ApiError && reason.status === 0) {
    return 'Aucune connexion réseau. Les données scolaires ne sont pas enregistrées hors ligne. Réessayez lorsque le réseau sera disponible.'
  }
  if (reason instanceof ApiError && reason.status === 401) {
    return 'Votre session a expiré. Veuillez vous reconnecter.'
  }
  if (reason instanceof ApiError && reason.status === 404) {
    return 'Aucun dossier élève n’est associé à ce compte. Contactez votre établissement.'
  }
  if (reason instanceof ApiError && reason.status === 403) {
    return 'Ce compte ne dispose pas des droits élève nécessaires.'
  }
  return 'Le portail élève est temporairement indisponible.'
}

function billingStatusLabel(status: string): string {
  const normalized = status.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toUpperCase().replaceAll(' ', '_')
  const labels: Record<string, string> = {
    A_PAYER: 'À payer', PARTIELLEMENT_PAYE: 'Partiellement payé', EN_ORDRE: 'En ordre',
    EN_RETARD: 'En retard', EXONERE: 'Exonéré',
  }
  return labels[normalized] ?? status
}

function portalDate(value: string | null): string {
  if (!value) return 'Date non disponible'
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return value.split('-').reverse().join('/')
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat('fr-CD', { dateStyle: 'medium' }).format(date)
}

export default function StudentPortalPage() {
  const [profile, setProfile] = useState<StudentPortalProfile | null>(null)
  const [status, setStatus] = useState<'loading' | 'success' | 'error'>('loading')
  const [error, setError] = useState('')
  const [periods, setPeriods] = useState<StudentAcademicPeriod[]>([])
  const [selectedPeriodId, setSelectedPeriodId] = useState('')
  const [record, setRecord] = useState<StudentAcademicRecord | null>(null)
  const [recordStatus, setRecordStatus] = useState<'idle' | 'loading' | 'success' | 'empty' | 'error'>('idle')
  const [recordError, setRecordError] = useState('')
  const [attendance, setAttendance] = useState<StudentAttendanceResponse | null>(null)
  const [attendanceStatus, setAttendanceStatus] = useState<'idle' | 'loading' | 'success' | 'error'>('idle')
  const [reportCards, setReportCards] = useState<StudentReportCard[]>([])
  const [reportCardsStatus, setReportCardsStatus] = useState<'loading' | 'success' | 'error'>('loading')
  const [reportCardDownloadError, setReportCardDownloadError] = useState('')
  const [billingItems, setBillingItems] = useState<StudentBillingItem[]>([])
  const [billingStatus, setBillingStatus] = useState<'loading' | 'ready' | 'error'>('loading')

  const loadBilling = useCallback(() => {
    setBillingStatus('loading')
    void getMyStudentBillingSummary()
      .then((summary) => { setBillingItems(summary.items); setBillingStatus('ready') })
      .catch(() => { setBillingItems([]); setBillingStatus('error') })
  }, [])

  const downloadReportCard = async (reportCardId: string) => {
    setReportCardDownloadError('')
    try {
      const blob = await downloadMyReportCardPdf(reportCardId)
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `bulletin-${reportCardId}.pdf`
      anchor.click()
      URL.revokeObjectURL(url)
    } catch {
      setReportCardDownloadError('Le téléchargement du bulletin est temporairement indisponible.')
    }
  }

  const loadRecord = (periodId: string) => {
    setSelectedPeriodId(periodId)
    setRecord(null)
    setRecordError('')
    setRecordStatus('loading')
    setAttendance(null)
    setAttendanceStatus('loading')
    void getMyAcademicRecord(periodId)
      .then((loaded) => {
        setRecord(loaded)
        setRecordStatus('success')
      })
      .catch((reason: unknown) => {
        if (reason instanceof ApiError && reason.status === 404) {
          setRecordStatus('empty')
          return
        }
        setRecordError('Les résultats de cette période sont temporairement indisponibles.')
        setRecordStatus('error')
      })
    void getMyAttendance(periodId)
      .then((loaded) => {
        setAttendance(loaded)
        setAttendanceStatus('success')
      })
      .catch(() => {
        setAttendanceStatus('error')
      })
  }

  const load = (reset = true) => {
    if (reset) {
      setStatus('loading')
      setError('')
      setPeriods([])
      setSelectedPeriodId('')
      setRecord(null)
      setRecordStatus('idle')
    }
    void Promise.all([getMyStudentProfile(), getMyAcademicPeriods(), getMyReportCards()])
      .then(([loaded, availablePeriods, availableReportCards]) => {
        setProfile(loaded)
        setPeriods(availablePeriods)
        setReportCards(availableReportCards)
        setReportCardsStatus('success')
        setStatus('success')
        loadBilling()
        if (availablePeriods[0]) loadRecord(availablePeriods[0].id)
      })
      .catch((reason: unknown) => {
        setProfile(null)
        setError(errorMessage(reason))
        setReportCardsStatus('error')
        setStatus('error')
      })
  }

  useEffect(() => {
    void Promise.all([getMyStudentProfile(), getMyAcademicPeriods(), getMyReportCards()])
      .then(([loaded, availablePeriods, availableReportCards]) => {
        setProfile(loaded)
        setPeriods(availablePeriods)
        setReportCards(availableReportCards)
        setReportCardsStatus('success')
        setStatus('success')
        loadBilling()
        if (availablePeriods[0]) loadRecord(availablePeriods[0].id)
      })
      .catch((reason: unknown) => {
        setError(errorMessage(reason))
        setReportCardsStatus('error')
        setStatus('error')
      })
  }, [])

  if (status === 'loading') {
    return <section className="student-portal__state" aria-busy="true"><span className="student-portal__loader" aria-hidden="true" /><h1>Ouverture de votre espace élève</h1><p>Nous chargeons vos informations scolaires.</p></section>
  }

  if (status === 'error') {
    return (
      <section className="student-portal__state" role="alert">
        <span className="student-portal__state-mark" aria-hidden="true">!</span>
        <h1>Espace élève indisponible</h1>
        <p>{error}</p>
        <button type="button" onClick={() => load()}>Réessayer</button>
      </section>
    )
  }

  if (!profile) return null

  return (
    <section className="portal-content student-portal" aria-labelledby="student-portal-title">
      <header className="student-portal__hero">
        <div className="student-portal__identity">
          <span className="student-portal__avatar" aria-hidden="true">{profile.student.first_name.trim().charAt(0)}{profile.student.last_name.trim().charAt(0)}</span>
          <div><p className="student-portal__eyebrow">Mon espace élève</p><h1 id="student-portal-title">{profile.student.first_name} {profile.student.last_name}</h1><p className="student-portal__email">{profile.student.email ?? 'Adresse e-mail non renseignée'}</p></div>
        </div>
        <div className={`student-portal__school-status${profile.assignment && profile.academic_year ? ' is-active' : ''}`}><span className="student-portal__status-dot" aria-hidden="true" /><div><strong>{profile.assignment && profile.academic_year ? 'Affectation active' : 'Affectation à confirmer'}</strong><span>{profile.academic_year?.label ?? 'Année scolaire non renseignée'}</span></div></div>
      </header>
      <nav className="student-portal__navigation" aria-label="Accès rapide"><a href="#student-fees">Mes frais</a><a href="#student-results">Résultats et présences</a><a href="#student-documents">Documents</a><a href="#student-report-cards">Bulletins</a></nav>
      <PublishedAnnouncements />
      <section className="portal-content__section" aria-labelledby="student-school-title">
        <h2 id="student-school-title">Scolarité</h2>
        {profile.assignment && profile.academic_year ? (
          <p>
            Votre affectation est active pour l’année scolaire {profile.academic_year.label}.
          </p>
        ) : (
          <p>Aucune affectation active n’est disponible. Contactez le secrétariat de votre établissement si cette situation vous semble incorrecte.</p>
        )}
      </section>
      <section className="portal-content__section" id="student-fees" aria-labelledby="student-billing-title">
        <div className="student-portal__section-heading"><div><p className="student-portal__eyebrow">Suivi financier</p><h2 id="student-billing-title">Mes frais scolaires</h2></div>{billingStatus === 'ready' && billingItems.length > 0 ? <span className={`student-portal__billing-summary${billingItems.some((item) => Number(item.amount_remaining) > 0) ? ' has-balance' : ''}`}>{billingItems.some((item) => Number(item.amount_remaining) > 0) ? `${billingItems.filter((item) => Number(item.amount_remaining) > 0).length} frais à régler` : 'Tout est en ordre'}</span> : null}</div>
        {billingStatus === 'loading' ? <p aria-busy="true">Chargement de vos frais…</p> : null}
        {billingStatus === 'error' ? <p className="student-portal__inline-error" role="alert">La situation financière est temporairement indisponible. <button type="button" onClick={loadBilling}>Réessayer</button></p> : null}
        {billingStatus === 'ready' && billingItems.length === 0 ? <p>Aucun frais ne vous a été attribué pour le moment.</p> : null}
        {billingStatus === 'ready' && billingItems.length > 0 ? (
          <div className="portal-content__table-scroll"><table className="finance-table student-portal__table">
            <thead><tr><th>Frais</th><th>Période</th><th>Échéance</th><th>Montant dû</th><th>Payé</th><th>Reste</th><th>Statut</th></tr></thead>
            <tbody>{billingItems.map((item) => <tr key={item.charge_id}>
              <td><strong>{item.fee_name}</strong><span className="student-portal__fee-currency">{item.currency}</span></td><td>{[item.academic_year_label, item.period_name].filter(Boolean).join(' · ') || '—'}</td><td>{item.due_date ? portalDate(item.due_date) : '—'}</td>
              <td>{formatMoney(item.amount_due, item.currency)}</td><td>{formatMoney(item.amount_paid, item.currency)}</td><td className={Number(item.amount_remaining) > 0 ? 'student-portal__amount-due' : ''}>{formatMoney(item.amount_remaining, item.currency)}</td><td><span className={`student-portal__badge student-portal__badge--${billingStatusLabel(item.status).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replaceAll(' ', '-')}`}>{billingStatusLabel(item.status)}</span></td>
            </tr>)}</tbody>
          </table></div>
        ) : null}
      </section>
      <section className="portal-content__section" id="student-results" aria-labelledby="student-data-title">
        <div className="student-portal__section-heading"><div><p className="student-portal__eyebrow">Vie scolaire</p><h2 id="student-data-title">Résultats et présences</h2></div></div>
        {periods.length === 0 ? (
          <p>Aucun résultat académique n’est disponible pour le moment.</p>
        ) : (
          <>
            <label className="student-portal__period" htmlFor="student-period">Période scolaire
            <select id="student-period" value={selectedPeriodId} onChange={(event) => loadRecord(event.target.value)}>
              {periods.map((period) => (
                <option key={period.id} value={period.id}>
                  {period.name ?? period.id}
                </option>
              ))}
            </select></label>
            {recordStatus === 'loading' && <p aria-busy="true">Chargement des résultats…</p>}
            {recordStatus === 'empty' && <p>Aucun résultat n’est disponible pour cette période.</p>}
            {recordStatus === 'error' && <p role="alert">{recordError}</p>}
            {recordStatus === 'success' && record && (
              <dl className="student-portal__metrics">
                <div><dt>Moyenne générale</dt><dd>{record.general_average}</dd></div>
                <div><dt>Matières à reprendre</dt><dd>{record.failed_subjects}</dd></div>
                <div><dt>Crédits obtenus</dt><dd>{record.credits_obtained} <span>/ {record.total_credits}</span></dd></div>
              </dl>
            )}
            {recordStatus === 'success' && record && record.subject_results.length > 0 && (
              <div className="portal-content__table-scroll"><table className="student-portal__table">
                <caption>Résultats par matière</caption>
                <thead>
                  <tr><th>Matière</th><th>Moyenne</th><th>Coefficient</th></tr>
                </thead>
                <tbody>
                  {record.subject_results.map((subject) => (
                    <tr key={subject.subject_id}>
                      <td>{subject.subject_name ?? subject.subject_id}</td>
                      <td>{subject.average}</td>
                      <td>{subject.coefficient}</td>
                    </tr>
                  ))}
                </tbody>
              </table></div>
            )}
            <section className="student-portal__attendance" aria-labelledby="student-attendance-title">
              <h3 id="student-attendance-title">Présences et absences</h3>
              {attendanceStatus === 'loading' && <p aria-busy="true">Chargement des présences…</p>}
              {attendanceStatus === 'error' && <p role="alert">Les présences sont temporairement indisponibles.</p>}
              {attendanceStatus === 'success' && attendance && (
                attendance.records.length === 0 ? (
                  <p>Aucun relevé de présence pour cette période.</p>
                ) : (
                  <>
                    <p className="student-portal__attendance-summary"><strong>{attendance.statistics.absences}</strong> {attendance.statistics.absences === 1 ? 'absence' : 'absences'} <span aria-hidden="true">·</span> <strong>{attendance.statistics.lates}</strong> {attendance.statistics.lates === 1 ? 'retard' : 'retards'}.</p>
                    <div className="portal-content__table-scroll"><table className="student-portal__table">
                      <caption>Relevés de présence</caption>
                      <thead><tr><th>Date</th><th>Statut</th><th>Justifiée</th></tr></thead>
                      <tbody>
                        {attendance.records.map((entry) => (
                          <tr key={entry.id}>
                            <td>{portalDate(entry.attendance_date)}</td>
                            <td>{entry.status === 'ABSENT' ? 'Absent' : entry.status === 'LATE' ? 'En retard' : 'Présent'}</td>
                            <td>{entry.justified ? 'Oui' : 'Non'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table></div>
                  </>
                )
              )}
            </section>
          </>
        )}
      </section>
      <div id="student-documents"><PortalDocumentRequests audience="student" studentId={profile.student.id} /></div>
      <section className="portal-content__section" id="student-report-cards" aria-labelledby="student-report-cards-title">
        <div className="student-portal__section-heading"><div><p className="student-portal__eyebrow">Documents scolaires</p><h2 id="student-report-cards-title">Bulletins officiels</h2></div></div>
        {reportCardsStatus === 'loading' && <p aria-busy="true">Chargement des bulletins…</p>}
        {reportCardsStatus === 'error' && <p role="alert">Les bulletins sont temporairement indisponibles.</p>}
        {reportCardsStatus === 'success' && reportCards.length === 0 && (
          <p>Aucun bulletin officiel disponible.</p>
        )}
        {reportCardsStatus === 'success' && reportCards.length > 0 && (
          <ul className="student-portal__report-list">
            {reportCards.map((reportCard) => (
              <li key={reportCard.id}>
                <span className="student-portal__report-icon" aria-hidden="true">PDF</span><span className="student-portal__report-meta"><strong>Bulletin · version {reportCard.report_version}</strong><small>{reportCard.issued_at ? `Publié le ${portalDate(reportCard.issued_at)}` : 'Date non disponible'}</small></span>
                <button type="button" onClick={() => void downloadReportCard(reportCard.id)}>Télécharger</button>
              </li>
            ))}
          </ul>
        )}
        {reportCardDownloadError && <p role="alert">{reportCardDownloadError}</p>}
      </section>
    </section>
  )
}

