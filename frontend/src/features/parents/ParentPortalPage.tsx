import { useEffect, useState } from 'react'

import { ApiError } from '../../shared/api/client'
import { useSchoolBranding } from '../setup/school-branding'
import { PageHeader } from '../../shared/components/PageHeader/PageHeader'
import { ParentAISummaryCard } from '../ai/components/ParentAISummaryCard'
import PublishedAnnouncements from '../communications/PublishedAnnouncements'
import { PortalDocumentRequests } from '../students/components/PortalDocumentRequests'
import {
  downloadChildReportCardPdf,
  getChildAcademicPeriods,
  getChildAttendance,
  getChildBillingSummary,
  getChildReportCards,
  getParentChildren,
  type ParentChild,
  type ParentBillingItem,
  type ParentAcademicPeriod,
  type ParentAttendanceRecord,
  type ParentReportCard,
} from './parent-portal.service'

import './ParentPortalPage.css'
import '../../shared/styles/portals.css'
import '../finance/FinancePage.css'

function accessError(error: unknown): string {
  if (error instanceof ApiError && error.status === 0) {
    return 'Connexion indisponible. Les données des élèves ne sont pas conservées hors ligne.'
  }
  if (error instanceof ApiError && error.status === 401) {
    return 'Votre session a expiré. Reconnectez-vous pour consulter cet espace.'
  }
  if (error instanceof ApiError && error.status === 403) {
    return 'Cet espace est réservé aux responsables associés par votre établissement.'
  }
  return 'Le portail famille est temporairement indisponible.'
}

function relationshipLabel(value: string): string {
  void value
  return 'Association enregistrée par l’établissement'
}

function attendanceLabel(status: ParentAttendanceRecord['status']): string {
  if (status === 'ABSENT') return 'Absent'
  if (status === 'LATE') return 'En retard'
  return 'Présent'
}

function savePdf(blob: Blob, reportCardId: string) {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `bulletin-${reportCardId}.pdf`
  anchor.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 0)
}

export default function ParentPortalPage() {
  const { branding } = useSchoolBranding()
  const [children, setChildren] = useState<ParentChild[]>([])
  const [selectedStudentId, setSelectedStudentId] = useState('')
  const [cards, setCards] = useState<ParentReportCard[]>([])
  const [billingItems, setBillingItems] = useState<ParentBillingItem[]>([])
  const [attendancePeriods, setAttendancePeriods] = useState<ParentAcademicPeriod[]>([])
  const [attendancePeriodId, setAttendancePeriodId] = useState('')
  const [attendanceRecords, setAttendanceRecords] = useState<ParentAttendanceRecord[]>([])
  const [attendanceStatus, setAttendanceStatus] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const [attendancePeriodsStatus, setAttendancePeriodsStatus] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const [attendancePeriodsRetry, setAttendancePeriodsRetry] = useState(0)
  const [attendanceRetry, setAttendanceRetry] = useState(0)
  const [billingStatus, setBillingStatus] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const [childrenStatus, setChildrenStatus] = useState<'loading' | 'ready' | 'error'>('loading')
  const [cardsStatus, setCardsStatus] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const [error, setError] = useState('')
  const [downloadError, setDownloadError] = useState('')

  useEffect(() => {
    let active = true
    void getParentChildren()
      .then((loaded) => {
        if (!active) return
        setChildren(loaded)
        setSelectedStudentId(loaded[0]?.student.id ?? '')
        setCardsStatus(loaded.length > 0 ? 'loading' : 'idle')
        setChildrenStatus('ready')
      })
      .catch((reason: unknown) => {
        if (!active) return
        setError(accessError(reason))
        setChildrenStatus('error')
      })
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (!selectedStudentId) return
    let active = true
    setBillingStatus('loading')
    setAttendancePeriodsStatus('loading')
    setAttendancePeriodId('')
    setAttendanceRecords([])
    setAttendanceStatus('idle')
    void getChildBillingSummary(selectedStudentId)
      .then((summary) => {
        if (!active) return
        setBillingItems(summary.items)
        setBillingStatus('ready')
      })
      .catch(() => {
        if (!active) return
        setBillingItems([])
        setBillingStatus('error')
      })
    void getChildReportCards(selectedStudentId)
      .then((loaded) => {
        if (!active) return
        setCards(loaded)
        setCardsStatus('ready')
      })
      .catch((reason: unknown) => {
        if (!active) return
        setError(accessError(reason))
        setCardsStatus('error')
      })
    void getChildAcademicPeriods(selectedStudentId)
      .then((loaded) => {
        if (!active) return
        setAttendancePeriods(loaded)
        setAttendancePeriodId(loaded[0]?.id ?? '')
        setAttendancePeriodsStatus('ready')
      })
      .catch(() => {
        if (!active) return
        setAttendancePeriods([])
        setAttendancePeriodsStatus('error')
      })
    return () => { active = false }
  }, [selectedStudentId, attendancePeriodsRetry])

  useEffect(() => {
    if (!selectedStudentId || !attendancePeriodId) {
      setAttendanceRecords([])
      setAttendanceStatus('idle')
      return
    }
    let active = true
    setAttendanceStatus('loading')
    void getChildAttendance(selectedStudentId, attendancePeriodId)
      .then((loaded) => {
        if (!active) return
        setAttendanceRecords(loaded)
        setAttendanceStatus('ready')
      })
      .catch(() => {
        if (!active) return
        setAttendanceRecords([])
        setAttendanceStatus('error')
      })
    return () => { active = false }
  }, [selectedStudentId, attendancePeriodId, attendanceRetry])

  async function download(reportCardId: string) {
    setDownloadError('')
    try {
      savePdf(await downloadChildReportCardPdf(selectedStudentId, reportCardId), reportCardId)
    } catch {
      setDownloadError('Le téléchargement du bulletin est temporairement indisponible.')
    }
  }

  if (childrenStatus === 'loading') {
    return <section aria-busy="true" className="portal-content"><PageHeader eyebrow={'Famille · ' + branding.platform_name} title="Chargement de votre espace" description="Recuperation des bulletins associes a votre compte." /><p role="status">Chargement de votre espace famille...</p></section>
  }

  if (childrenStatus === 'error') {
    return (
      <section className="portal-content"><PageHeader eyebrow={'Famille · ' + branding.platform_name} title="Portail famille indisponible" description="Votre espace n'a pas pu etre charge." /><div className="portal-content__state" role="alert"><p>{error}</p></div></section>
    )
  }

  return (
    <section className="portal-content" aria-labelledby="parent-portal-title">
      <PageHeader titleId="parent-portal-title" eyebrow={'Famille · ' + branding.platform_name} title="Espace parent" description="Consultez les bulletins officiels des eleves associes a votre compte." />
      <PublishedAnnouncements />

      {children.length === 0 ? (
        <p role="status">Aucun élève n’est associé à votre compte. Contactez votre établissement.</p>
      ) : (
        <>
          <label className="role-portal__field" htmlFor="parent-child">
            Élève
            <select
              id="parent-child"
              value={selectedStudentId}
              onChange={(event) => {
                setSelectedStudentId(event.target.value)
                setCards([])
                setCardsStatus('loading')
                setError('')
                setAttendancePeriodId('')
              }}
            >
              {children.map(({ student, relationship_type }) => (
                <option key={student.id} value={student.id}>
                  {student.first_name} {student.last_name} · {relationshipLabel(relationship_type)}
                </option>
              ))}
            </select>
          </label>

          <PortalDocumentRequests audience="parent" studentId={selectedStudentId} />

          <section className="portal-content__section" aria-labelledby="parent-attendance-title">
            <h2 id="parent-attendance-title">Présence</h2>
            {attendancePeriodsStatus === 'loading' ? <p role="status" aria-busy="true">Chargement des périodes…</p> : null}
            {attendancePeriodsStatus === 'error' ? (
              <div role="alert">
                <p>Les périodes de présence ne sont pas disponibles pour le moment.</p>
                <button type="button" onClick={() => setAttendancePeriodsRetry((value) => value + 1)}>Recharger les périodes</button>
              </div>
            ) : null}
            {attendancePeriodsStatus === 'ready' && attendancePeriods.length === 0 ? <p>Aucune période scolaire disponible pour cet élève.</p> : null}
            {attendancePeriodsStatus === 'ready' && attendancePeriods.length > 0 ? (
              <>
                <label className="role-portal__field" htmlFor="parent-attendance-period">
                  Période
                  <select id="parent-attendance-period" value={attendancePeriodId} onChange={(event) => setAttendancePeriodId(event.target.value)}>
                    {attendancePeriods.map((period) => <option key={period.id} value={period.id}>{period.name}</option>)}
                  </select>
                </label>
                {attendanceStatus === 'loading' ? <p role="status" aria-busy="true">Chargement des présences…</p> : null}
                {attendanceStatus === 'error' ? (
                  <div role="alert">
                    <p>Les présences ne sont pas disponibles pour le moment.</p>
                    <button type="button" onClick={() => setAttendanceRetry((value) => value + 1)}>Recharger les présences</button>
                  </div>
                ) : null}
                {attendanceStatus === 'ready' && attendanceRecords.length === 0 ? <p>Aucun relevé de présence pour cette période.</p> : null}
                {attendanceStatus === 'ready' && attendanceRecords.length > 0 ? (
                  <ul className="portal-content__list">
                    {attendanceRecords.map((record) => (
                      <li className="portal-content__item" key={record.id}>
                        <strong>{new Date(`${record.attendance_date}T12:00:00`).toLocaleDateString('fr-FR')}</strong>
                        <span>{attendanceLabel(record.status)}{record.status === 'ABSENT' && record.justified ? ' · Justifiée' : ''}</span>
                      </li>
                    ))}
                  </ul>
                ) : null}
              </>
            ) : null}
          </section>

          <section className="portal-content__section" aria-labelledby="parent-billing-title">
            <h2 id="parent-billing-title">Frais scolaires</h2>
            {billingStatus === 'loading' ? <p aria-busy="true">Chargement des frais…</p> : null}
            {billingStatus === 'error' ? <p role="alert">La situation financière est temporairement indisponible.</p> : null}
            {billingStatus === 'ready' && billingItems.length === 0 ? <p>Aucun frais attribué pour le moment.</p> : null}
            {billingStatus === 'ready' && billingItems.length > 0 ? (
              <div className="finance-table-scroll"><table className="finance-table">
                <thead><tr><th>Frais</th><th>Période</th><th>Échéance</th><th>Dû</th><th>Payé</th><th>Reste</th><th>Statut</th></tr></thead>
                <tbody>{billingItems.map((item) => <tr key={item.charge_id}>
                  <td>{item.fee_name}</td><td>{[item.academic_year_label, item.period_name].filter(Boolean).join(' · ') || '—'}</td>
                  <td>{item.due_date ?? '—'}</td><td>{item.amount_due} {item.currency}</td><td>{item.amount_paid} {item.currency}</td><td>{item.amount_remaining} {item.currency}</td><td>{item.status}</td>
                </tr>)}</tbody>
              </table></div>
            ) : null}
          </section>

          <section className="portal-content__section" aria-labelledby="parent-report-cards-title">
            <h2 id="parent-report-cards-title">Bulletins officiels</h2>
            {cardsStatus === 'loading' ? <p aria-busy="true">Chargement des bulletins…</p> : null}
            {cardsStatus === 'error' ? <p role="alert">{error}</p> : null}
            {cardsStatus === 'ready' && cards.length === 0 ? (
              <p>Aucun bulletin officiel n’est encore publié pour cet élève.</p>
            ) : null}
            {cardsStatus === 'ready' && cards.length > 0 ? (
              <ul className="portal-content__list">
                {cards.map((card) => (
                  <li className="portal-content__item" key={card.id}>
                    <div>
                      <h3>Bulletin officiel · version {card.report_version}</h3>
                      <p>{card.issued_at ? new Date(card.issued_at).toLocaleDateString('fr-FR') : 'Date de publication non renseignée'}</p>
                    </div>
                    <button type="button" onClick={() => void download(card.id)}>
                      Télécharger le PDF
                    </button>
                    <ParentAISummaryCard studentId={selectedStudentId} reportCardId={card.id} />
                  </li>
                ))}
              </ul>
            ) : null}
            {downloadError ? <p role="alert">{downloadError}</p> : null}
          </section>
        </>
      )}
    </section>
  )
}
