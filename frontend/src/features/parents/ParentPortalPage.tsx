import { useEffect, useState } from 'react'

import { ApiError } from '../../shared/api/client'
import { formatMoney } from '../../shared/utils/format'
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
  const labels: Record<string, string> = {
    MOTHER: 'Mère', FATHER: 'Père', PARENT: 'Parent', LEGAL_GUARDIAN: 'Responsable légal',
    GUARDIAN: 'Tuteur', OTHER: 'Responsable',
  }
  return labels[value] ?? 'Responsable associé par l’établissement'
}

function attendanceLabel(status: ParentAttendanceRecord['status']): string {
  if (status === 'ABSENT') return 'Absent'
  if (status === 'LATE') return 'En retard'
  return 'Présent'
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
  if (!value) return '—'
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return value.split('-').reverse().join('/')
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat('fr-CD', { dateStyle: 'medium' }).format(date)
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
  const selectedChild = children.find(({ student }) => student.id === selectedStudentId)
  const outstandingBalances = billingItems.reduce<Record<string, number>>((totals, item) => {
    const remaining = Number(item.amount_remaining)
    if (Number.isFinite(remaining) && remaining > 0) totals[item.currency] = (totals[item.currency] ?? 0) + remaining
    return totals
  }, {})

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
    return <section aria-busy="true" className="portal-content parent-portal__state"><span className="parent-portal__loader" aria-hidden="true" /><PageHeader eyebrow={'Famille · ' + branding.platform_name} title="Ouverture de votre espace famille" description="Nous chargeons les informations de vos enfants." /><p role="status">Chargement de votre espace famille…</p></section>
  }

  if (childrenStatus === 'error') {
    return (
      <section className="portal-content parent-portal__state"><PageHeader eyebrow={'Famille · ' + branding.platform_name} title="Portail famille indisponible" description="Votre espace n’a pas pu être chargé." /><div className="portal-content__state" role="alert"><p>{error}</p></div></section>
    )
  }

  return (
    <section className="portal-content parent-portal" aria-labelledby="parent-portal-title">
      <PageHeader titleId="parent-portal-title" eyebrow={'Famille · ' + branding.platform_name} title="Espace parent" description="Suivez la scolarité, les frais et les informations de vos enfants depuis un seul endroit." />
      <PublishedAnnouncements />

      {children.length === 0 ? (
        <section className="parent-portal__empty" role="status"><span className="parent-portal__empty-mark" aria-hidden="true">i</span><div><h2>Aucun élève associé</h2><p>Aucun élève n’est associé à votre compte. Contactez le secrétariat de votre établissement pour vérifier votre dossier.</p></div></section>
      ) : (
        <>
          <section className="parent-portal__child-panel" aria-label="Élève suivi">
            {selectedChild ? <div className="parent-portal__child-identity"><span className="parent-portal__avatar" aria-hidden="true">{selectedChild.student.first_name.trim().charAt(0)}{selectedChild.student.last_name.trim().charAt(0)}</span><div><p className="parent-portal__eyebrow">Dossier suivi</p><h2>{selectedChild.student.first_name} {selectedChild.student.last_name}</h2><p>{relationshipLabel(selectedChild.relationship_type)}{selectedChild.student.registration_number ? ` · Matricule ${selectedChild.student.registration_number}` : ''}</p></div></div> : null}
            <label className="parent-portal__child-select" htmlFor="parent-child">Changer d’élève
              <select id="parent-child" value={selectedStudentId} onChange={(event) => { setSelectedStudentId(event.target.value); setCards([]); setCardsStatus('loading'); setError(''); setAttendancePeriodId('') }}>
                {children.map(({ student, relationship_type }) => <option key={student.id} value={student.id}>{student.first_name} {student.last_name} · {relationshipLabel(relationship_type)}</option>)}
              </select>
            </label>
          </section>
          <nav className="parent-portal__navigation" aria-label="Accès rapide"><a href="#parent-attendance">Présences</a><a href="#parent-fees">Frais scolaires</a><a href="#parent-documents">Documents</a><a href="#parent-report-cards">Bulletins</a></nav>

          <div id="parent-documents"><PortalDocumentRequests audience="parent" studentId={selectedStudentId} /></div>

          <section className="portal-content__section" id="parent-attendance" aria-labelledby="parent-attendance-title">
            <div className="parent-portal__section-heading"><div><p className="parent-portal__eyebrow">Vie scolaire</p><h2 id="parent-attendance-title">Présences et absences</h2></div></div>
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
                  <>
                    <div className="parent-portal__attendance-summary"><div><strong>{attendanceRecords.filter((record) => record.status === 'ABSENT').length}</strong><span>Absences</span></div><div><strong>{attendanceRecords.filter((record) => record.status === 'LATE').length}</strong><span>Retards</span></div><div><strong>{attendanceRecords.filter((record) => record.status === 'ABSENT' && record.justified).length}</strong><span>Justifiées</span></div></div>
                    <div className="portal-content__table-scroll"><table className="parent-portal__table"><caption>Relevé de présence pour la période choisie</caption><thead><tr><th>Date</th><th>Statut</th><th>Justification</th></tr></thead><tbody>{attendanceRecords.map((record) => <tr key={record.id}><td>{portalDate(record.attendance_date)}</td><td><span className={`parent-portal__attendance-badge parent-portal__attendance-badge--${record.status.toLowerCase()}`}>{attendanceLabel(record.status)}</span></td><td>{record.status === 'ABSENT' ? record.justified ? 'Justifiée' : 'Non justifiée' : '—'}</td></tr>)}</tbody></table></div>
                  </>
                ) : null}
              </>
            ) : null}
          </section>

          <section className="portal-content__section" id="parent-fees" aria-labelledby="parent-billing-title">
            <div className="parent-portal__section-heading"><div><p className="parent-portal__eyebrow">Suivi financier</p><h2 id="parent-billing-title">Frais scolaires</h2></div>{billingStatus === 'ready' && billingItems.length > 0 ? <span className={`parent-portal__billing-summary${billingItems.some((item) => Number(item.amount_remaining) > 0) ? ' has-balance' : ''}`}>{billingItems.some((item) => Number(item.amount_remaining) > 0) ? `${billingItems.filter((item) => Number(item.amount_remaining) > 0).length} frais à régler` : 'Tout est en ordre'}</span> : null}</div>
            {billingStatus === 'ready' && Object.keys(outstandingBalances).length > 0 ? <div className="parent-portal__balances" aria-label="Montant restant à régler">{Object.entries(outstandingBalances).map(([currency, amount]) => <div className="parent-portal__balance" key={currency}><span>Reste à régler · {currency}</span><strong>{formatMoney(String(amount), currency as 'USD' | 'CDF')}</strong></div>)}</div> : null}
            {billingStatus === 'loading' ? <p aria-busy="true">Chargement des frais…</p> : null}
            {billingStatus === 'error' ? <p role="alert">La situation financière est temporairement indisponible.</p> : null}
            {billingStatus === 'ready' && billingItems.length === 0 ? <p>Aucun frais attribué pour le moment.</p> : null}
            {billingStatus === 'ready' && billingItems.length > 0 ? (
              <div className="portal-content__table-scroll"><table className="finance-table parent-portal__table">
                <thead><tr><th>Frais</th><th>Période</th><th>Échéance</th><th>Montant dû</th><th>Payé</th><th>Reste</th><th>Statut</th></tr></thead>
                <tbody>{billingItems.map((item) => <tr key={item.charge_id}>
                  <td><strong>{item.fee_name}</strong><span className="parent-portal__fee-currency">{item.currency}</span></td><td>{[item.academic_year_label, item.period_name].filter(Boolean).join(' · ') || '—'}</td>
                  <td>{portalDate(item.due_date)}</td><td>{formatMoney(item.amount_due, item.currency)}</td><td>{formatMoney(item.amount_paid, item.currency)}</td><td className={Number(item.amount_remaining) > 0 ? 'parent-portal__amount-due' : ''}>{formatMoney(item.amount_remaining, item.currency)}</td><td><span className={`parent-portal__billing-badge parent-portal__billing-badge--${billingStatusLabel(item.status).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replaceAll(' ', '-')}`}>{billingStatusLabel(item.status)}</span></td>
                </tr>)}</tbody>
              </table></div>
            ) : null}
          </section>

          <section className="portal-content__section" id="parent-report-cards" aria-labelledby="parent-report-cards-title">
            <div className="parent-portal__section-heading"><div><p className="parent-portal__eyebrow">Documents scolaires</p><h2 id="parent-report-cards-title">Bulletins officiels</h2></div></div>
            {cardsStatus === 'loading' ? <p aria-busy="true">Chargement des bulletins…</p> : null}
            {cardsStatus === 'error' ? <p role="alert">{error}</p> : null}
            {cardsStatus === 'ready' && cards.length === 0 ? (
              <p>Aucun bulletin officiel n’est encore publié pour cet élève.</p>
            ) : null}
            {cardsStatus === 'ready' && cards.length > 0 ? (
              <ul className="portal-content__list">
                {cards.map((card) => (
                  <li className="portal-content__item parent-portal__report" key={card.id}>
                    <span className="parent-portal__report-mark" aria-hidden="true">PDF</span><div className="parent-portal__report-info"><h3>Bulletin officiel · version {card.report_version}</h3><p>{card.issued_at ? `Publié le ${portalDate(card.issued_at)}` : 'Date de publication non renseignée'}</p></div>
                    <button type="button" onClick={() => void download(card.id)}>Télécharger</button>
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
