import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import { getStudentRiskAIDiagnosis, type StudentRiskAIDiagnosis } from '../ai.service'
import { AIIcon } from '../../../shared/components/AIIcon/AIIcon'
import { listStaffDirectory, type StaffMember } from '../../admin/staff.service'
import { createStudentSupportIntervention } from '../../students/student-support.service'
import './StudentRiskAIDiagnosisPanel.css'

const MIN_FOLLOW_UP_DATE = new Date().toISOString().slice(0, 10)

type StudentRiskAIDiagnosisPanelProps = {
  studentId: string
  academicPeriodId: string
}

function riskBadgeClass(level: string): string {
  const norm = level.toLowerCase()
  if (norm === 'low' || norm === 'faible') return 'student-risk-ai-panel__level-badge--low'
  if (norm === 'medium' || norm === 'modere' || norm === 'moyen') {
    return 'student-risk-ai-panel__level-badge--medium'
  }
  return 'student-risk-ai-panel__level-badge--high'
}

function riskLabel(level: string): string {
  const norm = level.toLowerCase()
  if (norm === 'low' || norm === 'faible') return 'Risque Faible'
  if (norm === 'medium' || norm === 'modere' || norm === 'moyen') return 'Risque Modéré'
  if (norm === 'high' || norm === 'eleve') return 'Risque Élevé'
  return level
}

export function StudentRiskAIDiagnosisPanel({
  studentId,
  academicPeriodId,
}: StudentRiskAIDiagnosisPanelProps) {
  const [diagnosis, setDiagnosis] = useState<StudentRiskAIDiagnosis | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [staff, setStaff] = useState<StaffMember[]>([])
  const [assigneeId, setAssigneeId] = useState('')
  const [followUpDate, setFollowUpDate] = useState('')
  const [objective, setObjective] = useState('')
  const [interventionType, setInterventionType] = useState('ACADEMIC')
  const [savingIntervention, setSavingIntervention] = useState(false)
  const [savedIntervention, setSavedIntervention] = useState<string | null>(null)
  const [interventionError, setInterventionError] = useState<string | null>(null)

  useEffect(() => {
    void listStaffDirectory({ limit: 100 }).then((members) => {
      const teachers = members.filter((member) => ['PROF', 'TEACHER'].includes(member.role))
      setStaff(teachers)
      if (teachers[0]) setAssigneeId(teachers[0].user_id)
    }).catch(() => setStaff([]))
  }, [])

  const handleDiagnose = async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await getStudentRiskAIDiagnosis(studentId, academicPeriodId)
      setDiagnosis(data)
      setObjective(data.diagnostic_summary)
      setSavedIntervention(null)
    } catch {
      setError('Impossible de générer le diagnostic de risque pour cette période.')
    } finally {
      setLoading(false)
    }
  }

  const handleCreateIntervention = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!diagnosis || !assigneeId || !followUpDate || diagnosis.action_plan.length === 0) return
    setSavingIntervention(true)
    setInterventionError(null)
    setSavedIntervention(null)
    const normalizedRisk = /high|élev|eleve/i.test(diagnosis.risk_level) ? 'HIGH'
      : /medium|modér|modere|moyen/i.test(diagnosis.risk_level) ? 'MEDIUM' : 'LOW'
    try {
      const intervention = await createStudentSupportIntervention({
        student_id: studentId,
        academic_period_id: academicPeriodId,
        assigned_to: assigneeId,
        intervention_type: interventionType,
        priority: normalizedRisk,
        objective,
        action_plan: diagnosis.action_plan.slice(0, 10),
        follow_up_date: followUpDate,
        source_risk_level: normalizedRisk,
        source_risk_score: diagnosis.risk_score,
      })
      setSavedIntervention(intervention.id)
    } catch {
      setInterventionError("Impossible d'enregistrer le plan de suivi. Vérifiez les habilitations et les données.")
    } finally {
      setSavingIntervention(false)
    }
  }

  return (
    <section className="student-risk-ai-panel" aria-labelledby="ai-diagnosis-title">
      <div className="student-risk-ai-panel__header">
        <h3 id="ai-diagnosis-title" className="student-risk-ai-panel__title">
          <AIIcon name="bot" /> Copilote IA — Diagnostic de Risque Précoce
        </h3>
        <button
          type="button"
          className="student-risk-ai-panel__btn"
          disabled={loading || !academicPeriodId}
          onClick={() => void handleDiagnose()}
        >
          {loading ? 'Diagnostic en cours…' : diagnosis ? 'Actualiser le diagnostic' : 'Lancer le diagnostic IA'}
        </button>
      </div>

      {error && <p className="student-risk-ai-panel__error" role="alert">{error}</p>}

      {diagnosis && (
        <div className="student-risk-ai-panel__result">
          <div className="student-risk-ai-panel__badges">
            <span className={`student-risk-ai-panel__level-badge ${riskBadgeClass(diagnosis.risk_level)}`}>
              {riskLabel(diagnosis.risk_level)}
            </span>
            <span className="student-risk-ai-panel__score">
              Score de risque : <strong>{diagnosis.risk_score} / 100</strong>
            </span>
          </div>

          <div className="student-risk-ai-panel__summary">
            {diagnosis.diagnostic_summary}
          </div>

          {diagnosis.root_causes.length > 0 && (
            <>
              <h4 className="student-risk-ai-panel__section-title">Facteurs et causes identifiés :</h4>
              <ul className="student-risk-ai-panel__list">
                {diagnosis.root_causes.map((cause, idx) => (
                  <li key={idx}>{cause}</li>
                ))}
              </ul>
            </>
          )}

          {diagnosis.action_plan.length > 0 && (
            <>
              <h4 className="student-risk-ai-panel__section-title">Plan de remédiation recommandé :</h4>
              <ul className="student-risk-ai-panel__list student-risk-ai-panel__list--action">
                {diagnosis.action_plan.map((action, idx) => (
                  <li key={idx}><AIIcon name="check" size={15} /> {action}</li>
                ))}
              </ul>
            </>
          )}
          <div className="student-risk-ai-panel__intervention">
            <h4 className="student-risk-ai-panel__section-title">Transformer ce diagnostic en suivi pédagogique</h4>
            <p>Le diagnostic ne déclenche aucune action automatique. La direction choisit un enseignant et valide le suivi.</p>
            {staff.length ? <form onSubmit={(event) => void handleCreateIntervention(event)}>
              <label>Enseignant responsable
                <select required value={assigneeId} onChange={(event) => setAssigneeId(event.target.value)}>
                  <option value="">Choisir un enseignant</option>
                  {staff.map((member) => <option key={member.user_id} value={member.user_id}>{member.email}</option>)}
                </select>
              </label>
              <label>Nature du suivi
                <select value={interventionType} onChange={(event) => setInterventionType(event.target.value)}>
                  <option value="ACADEMIC">Accompagnement académique</option>
                  <option value="ATTENDANCE">Assiduité et présence</option>
                  <option value="FAMILY_SUPPORT">Lien avec la famille</option>
                  <option value="WELLBEING">Bien-être et accompagnement</option>
                  <option value="OTHER">Autre</option>
                </select>
              </label>
              <label>Objectif
                <textarea required minLength={1} maxLength={1000} value={objective} onChange={(event) => setObjective(event.target.value)} />
              </label>
              <label>Date de suivi
                <input type="date" required min={MIN_FOLLOW_UP_DATE} value={followUpDate} onChange={(event) => setFollowUpDate(event.target.value)} />
              </label>
              <button type="submit" className="student-risk-ai-panel__btn" disabled={savingIntervention || !followUpDate || diagnosis.action_plan.length === 0}>
                {savingIntervention ? 'Enregistrement…' : 'Créer le plan de suivi'}
              </button>
            </form> : <p>Aucun enseignant actif disponible pour cette affectation.</p>}
            {savedIntervention ? <p className="student-risk-ai-panel__saved" role="status">Plan de suivi créé et affecté à l’enseignant.</p> : null}
            {interventionError ? <p className="student-risk-ai-panel__error" role="alert">{interventionError}</p> : null}
          </div>
        </div>
      )}
    </section>
  )
}
