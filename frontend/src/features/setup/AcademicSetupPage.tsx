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
      const activeCalendars = calendars.filter((calendar) => calendar.is_active)
      const hasPeriodForActiveYear = Boolean(activeYear && periods.some((period) =>
        period.academic_year_id === activeYear.id
        && activeCalendars.some((calendar) => calendar.id === period.academic_calendar_id),
      ))
      const requiredSteps: SetupStep[] = [
        {
          id: 'year',
          title: 'Année scolaire active',
          description: 'Créez l’année de référence puis activez-la explicitement.',
          done: Boolean(activeYear),
          to: '/app/academic-catalogues',
          action: 'Gérer les années',
        },
        {
          id: 'calendar',
          title: 'Calendrier académique',
          description: 'Définissez au moins un calendrier actif pour organiser les périodes.',
          done: activeCalendars.length > 0,
          to: '/app/academic-catalogues',
          action: 'Gérer les calendriers',
        },
        {
          id: 'period',
          title: 'Périodes de l’année active',
          description: 'Rattachez au moins une période à l’année active et à un calendrier actif.',
          done: hasPeriodForActiveYear,
          to: '/app/academic-catalogues',
          action: 'Gérer les périodes',
        },
        {
          id: 'structure',
          title: 'Structure scolaire',
          description: 'Activez une structure adaptée à votre établissement, à partir du modèle RDC ou de votre propre organisation.',
          done: structures.some((structure) => structure.status === 'ACTIVE'),
          to: '/app/setup',
          action: 'Configurer la structure',
        },
        {
          id: 'classes',
          title: 'Classes de l’établissement',
          description: 'Créez les classes utilisées pour les affectations annuelles des élèves.',
          done: classes.some((academicClass) => academicClass.active),
          to: '/app/classes',
          action: 'Gérer les classes',
        },
        {
          id: 'subjects',
          title: 'Catalogue des matières',
          description: 'Enregistrez les matières et leurs coefficients de référence.',
          done: subjects.some((subject) => subject.active),
          to: '/app/academic-catalogues',
          action: 'Gérer les matières',
        },
        {
          id: 'options',
          title: 'Options et filières',
          description: 'À configurer si votre établissement organise des options ou filières.',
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
  const progress = requiredSteps.length === 0
    ? 0
    : Math.round((completedRequiredSteps / requiredSteps.length) * 100)
  const isReady = requiredSteps.length > 0 && completedRequiredSteps === requiredSteps.length

  return (
    <main className="academic-setup">
      <header className="academic-setup__header">
        <p className="academic-setup__eyebrow">Mise en service</p>
        <h1>Préparer votre établissement</h1>
        <p>Suivez ces étapes pour rendre la configuration académique opérationnelle. Votre progression est calculée à partir des données enregistrées.</p>
        <Link className="academic-setup__branding-link" to="/app/branding">Personnaliser le nom, le logo et les couleurs</Link>
      </header>

      <AcademicStructureSection />
      <details
        className="academic-setup__disclosure"
        onToggle={(event) => { if (event.currentTarget.open) setPolicyOpened(true) }}
      >
        <summary>Personnaliser les règles de notation <span>Facultatif</span></summary>
        <p>À ouvrir si vos règles de notation diffèrent de celles utilisées actuellement dans votre établissement.</p>
        {policyOpened ? <AcademicPolicySection /> : null}
      </details>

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
                <h2>{isReady ? 'Configuration académique prête' : 'Configuration à compléter'}</h2>
                <p>{completedRequiredSteps} étape(s) obligatoire(s) sur {requiredSteps.length} terminée(s).</p>
              </div>
              <strong>{progress}%</strong>
            </div>
            <div
              className="academic-setup__progress-track"
              role="progressbar"
              aria-label="Progression des étapes obligatoires"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={progress}
            >
              <span style={{ width: progress + '%' }} />
            </div>
            {isReady ? (
              <p className="academic-setup__ready-note">Les prérequis académiques essentiels sont présents. Vous pouvez poursuivre avec les inscriptions et les affectations.</p>
            ) : (
              <p className="academic-setup__hint">Les étapes facultatives ne bloquent pas la mise en service.</p>
            )}
          </section>

          <section className="academic-setup__steps" aria-labelledby="academic-setup-steps-title">
            <h2 id="academic-setup-steps-title">Liste de vérification</h2>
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
                      <a href="#academic-structure">{step.action}</a>
                    ) : <Link to={step.to}>{step.action}</Link>}
                  </div>
                </li>
              ))}
            </ol>
          </section>
        </>
      ) : null}
    </main>
  )
}

