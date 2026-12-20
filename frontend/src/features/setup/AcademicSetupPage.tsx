import { Icon } from '../../shared/components/Icon'
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { ApiError } from '../../shared/api/client'
import { listAcademicCalendars, listAcademicPeriods, listSubjects } from '../academic-catalogues/academic-catalogue.service'
import { listAcademicYears } from '../enrollments/enrollment.service'
import { listAcademicClasses, listAcademicOptions } from '../classes/classes.service'
import { listAcademicStructures } from './academic-structure.service'
import { AcademicStructureSection } from './AcademicStructureSection'
import { AcademicPolicySection } from './AcademicPolicySection'
import './AcademicSetupPage.css'
import './AcademicStructureSection.css'
import './AcademicPolicySection.css'

type SetupStep = {
  id: string
  title: string
  description: string
  done: boolean
  optional?: boolean
  to: string
  action: string
}

function errorText(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 401) return 'Votre session a expiré. Reconnectez-vous.'
    if (error.status === 403) return 'Votre compte ne peut pas consulter la configuration de cet établissement.'
    if (error.status === 0) return 'Le serveur API est inaccessible. Vérifiez votre connexion puis réessayez.'
  }
  return 'La progression de configuration ne peut pas être chargée pour le moment.'
}

export default function AcademicSetupPage() {
  const [steps, setSteps] = useState<SetupStep[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [policyOpened, setPolicyOpened] = useState(false)
  const [structureEditorOpened, setStructureEditorOpened] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [years, calendars, periods, classes, subjects, options, structures] = await Promise.all([
        listAcademicYears(),
        listAcademicCalendars(),
        listAcademicPeriods(),
        listAcademicClasses(),
        listSubjects(),
        listAcademicOptions(),
        listAcademicStructures(),
      ])

      const activeYear = years.find((year) => year.status === 'ACTIVE')
      const draftYear = years.find((year) => year.status === 'DRAFT')
      const activeCalendars = calendars.filter((calendar) => calendar.is_active)
      const activeStructure = structures.find((structure) => structure.status === 'ACTIVE')
      const draftStructure = structures.find((structure) => structure.status === 'DRAFT')
      const hasPeriodForActiveYear = Boolean(activeYear && periods.some((period) =>
        period.academic_year_id === activeYear.id
        && activeCalendars.some((calendar) => calendar.id === period.academic_calendar_id),
      ))
      const requiredSteps: SetupStep[] = [
        {
          id: 'structure',
          title: 'Structure scolaire',
          description: activeStructure
            ? 'Une structure est déjà active pour votre école.'
            : draftStructure
              ? 'La structure est créée. Vérifiez-la puis activez-la.'
              : 'Commencez avec le modèle RDC, déjà prêt. Vous pourrez le personnaliser ensuite.',
          done: Boolean(activeStructure),
          to: activeStructure ? '#academic-structure-settings' : '#academic-structure',
          action: activeStructure ? 'Modifier la structure' : draftStructure ? 'Activer la structure' : 'Créer la structure',
        },
        {
          id: 'year',
          title: 'Année scolaire',
          description: activeYear
            ? 'L’année active est utilisée pour les inscriptions et le suivi des élèves.'
            : draftYear
              ? 'L’année est créée. Activez-la pour commencer les inscriptions.'
              : 'Créez une année, puis activez-la pour commencer les inscriptions.',
          done: Boolean(activeYear),
          to: '/app/academic-catalogues#years-title',
          action: draftYear ? 'Activer l’année scolaire' : 'Ajouter l’année scolaire',
        },
        {
          id: 'calendar',
          title: 'Calendrier académique',
          description: 'Créez le calendrier qui servira à organiser les périodes.',
          done: activeCalendars.length > 0,
          to: '/app/academic-catalogues#calendars-title',
          action: 'Ajouter un calendrier',
        },
        {
          id: 'period',
          title: 'Périodes scolaires',
          description: 'Ajoutez au moins une période à l’année et au calendrier choisis.',
          done: hasPeriodForActiveYear,
          to: '/app/academic-catalogues#periods-title',
          action: 'Ajouter une période',
        },
        {
          id: 'classes',
          title: 'Classes',
          description: 'Ajoutez les classes dans lesquelles inscrire les élèves.',
          done: classes.some((academicClass) => academicClass.active),
          to: '/app/classes',
          action: 'Ajouter une classe',
        },
        {
          id: 'subjects',
          title: 'Matières',
          description: 'Ajoutez les matières utilisées pour les résultats scolaires.',
          done: subjects.some((subject) => subject.active),
          to: '/app/academic-catalogues#subjects-title',
          action: 'Ajouter une matière',
        },
        {
          id: 'options',
          title: 'Options et filières',
          description: 'À ajouter seulement si votre établissement utilise des options ou des filières.',
          done: options.some((option) => option.active),
          optional: true,
          to: '/app/classes',
          action: 'Gérer les options',
        },
      ]
      setSteps(requiredSteps)
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void Promise.resolve().then(load)
  }, [load])

  const requiredSteps = steps.filter((step) => !step.optional)
  const completedRequiredSteps = requiredSteps.filter((step) => step.done).length
  const nextStep = requiredSteps.find((step) => !step.done)
  const nextStepNumber = nextStep ? requiredSteps.indexOf(nextStep) + 1 : requiredSteps.length
  const structureStep = requiredSteps.find((step) => step.id === 'structure')
  const progress = requiredSteps.length === 0
    ? 0
    : Math.round((completedRequiredSteps / requiredSteps.length) * 100)
  const isReady = requiredSteps.length > 0 && completedRequiredSteps === requiredSteps.length

  return (
    <main className="academic-setup">
      <header className="academic-setup__header">
        <p className="academic-setup__eyebrow">Mise en service</p>
        <h1>Mettre votre école en service</h1>
        <p>Commencez par la prochaine action. Les réglages facultatifs peuvent attendre.</p>
        <Link className="academic-setup__branding-link" to="/app/branding">Personnaliser le nom et le logo</Link>
      </header>

      {error ? (
        <div className="academic-setup__alert" role="alert">
          <p>{error}</p>
          <button type="button" onClick={() => void load()} disabled={loading}>Réessayer</button>
        </div>
      ) : null}

      {loading ? (
        <p className="academic-setup__loading" role="status" aria-busy="true">Vérification de la configuration…</p>
      ) : steps.length > 0 ? (
        <>
          <section className="academic-setup__progress" aria-label="Progression de la configuration">
            <div className="academic-setup__progress-heading">
              <div>
                <h2>{isReady ? 'Votre école est prête' : 'Mise en service en cours'}</h2>
                <p>{completedRequiredSteps} sur {requiredSteps.length} étapes essentielles terminées</p>
              </div>
              <strong>{completedRequiredSteps}/{requiredSteps.length}</strong>
            </div>
            <div
              className="academic-setup__progress-track"
              role="progressbar"
              aria-label="Progression de la mise en service"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={progress}
            >
              <span style={{ width: progress + '%' }} />
            </div>
            {isReady ? (
              <p className="academic-setup__ready-note">Les réglages nécessaires sont faits. Vous pouvez commencer les inscriptions.</p>
            ) : (
              <p className="academic-setup__hint">Les options et règles avancées ne bloquent pas le démarrage.</p>
            )}
          </section>

          {nextStep ? (
            <section className="academic-setup__next" aria-labelledby="academic-setup-next-title">
              <p className="academic-setup__eyebrow">Prochaine étape · {nextStepNumber} sur {requiredSteps.length}</p>
              <h2 id="academic-setup-next-title">{nextStep.title}</h2>
              <p>{nextStep.description}</p>
              {nextStep.id === 'structure' ? (
                <a className="academic-setup__primary-action" href={nextStep.to}>
                  {nextStep.action}<Icon name="arrow-right" size={17} />
                </a>
              ) : (
                <Link className="academic-setup__primary-action" to={nextStep.to}>{nextStep.action}<Icon name="arrow-right" size={17} /></Link>
              )}
            </section>
          ) : (
            <section className="academic-setup__next academic-setup__next--ready" aria-labelledby="academic-setup-next-title">
              <p className="academic-setup__eyebrow">C’est prêt</p>
              <h2 id="academic-setup-next-title">Commencez les inscriptions</h2>
              <p>Ajoutez les élèves et rattachez-les à leurs classes.</p>
              <Link className="academic-setup__primary-action" to="/app/enrollments">Ouvrir les inscriptions<Icon name="arrow-right" size={17} /></Link>
            </section>
          )}

          {structureStep && !structureStep.done ? <AcademicStructureSection onProgressChange={load} /> : null}

          <details className="academic-setup__steps">
            <summary>
              <span>Voir toutes les étapes</span>
              <span>{completedRequiredSteps}/{requiredSteps.length} terminées</span>
            </summary>
            <ol>
              {steps.map((step, index) => (
                <li key={step.id} className={step.done ? 'academic-setup__step academic-setup__step--done' : 'academic-setup__step'}>
                  <span className="academic-setup__step-number" aria-hidden="true">{step.done ? <Icon name="check" size={16} /> : index + 1}</span>
                  <div className="academic-setup__step-content">
                    <div className="academic-setup__step-heading">
                      <h3>{step.title}</h3>
                      <span className={step.done ? 'academic-setup__status academic-setup__status--done' : step.optional ? 'academic-setup__status academic-setup__status--optional' : 'academic-setup__status'}>
                        {step.done ? 'Terminé' : step.optional ? 'Facultatif' : 'À faire'}
                      </span>
                    </div>
                    <p>{step.description}</p>
                    {step.id === 'structure' ? (
                      <a href={step.to}>{step.action}</a>
                    ) : <Link to={step.to}>{step.action}</Link>}
                  </div>
                </li>
              ))}
            </ol>
          </details>

          {structureStep?.done ? (
            <details
              className="academic-setup__disclosure academic-setup__structure-disclosure"
              id="academic-structure-settings"
              onToggle={(event) => setStructureEditorOpened(event.currentTarget.open)}
            >
              <summary>Modifier la structure scolaire <span>Déjà configurée</span></summary>
              {structureEditorOpened ? <AcademicStructureSection onProgressChange={load} /> : null}
            </details>
          ) : null}

          <details
            className="academic-setup__disclosure academic-setup__policy-disclosure"
            onToggle={(event) => { if (event.currentTarget.open) setPolicyOpened(true) }}
          >
            <summary>Règles de notation personnalisées <span>Facultatif</span></summary>
            <p>À configurer si votre école utilise un système de notation particulier.</p>
            {policyOpened ? <AcademicPolicySection /> : null}
          </details>
        </>
      ) : null}
    </main>
  )
}

