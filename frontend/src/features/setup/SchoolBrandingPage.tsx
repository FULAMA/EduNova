import { useEffect, useState, type ChangeEvent } from 'react'
import { Link } from 'react-router-dom'

import { ApiError } from '../../shared/api/client'
import { Icon } from '../../shared/components/Icon'
import {
  mixHex, readablePrimary, saveSchoolBranding, schoolPalettes, schoolTheme,
  SchoolMark, useSchoolBranding, type SchoolBrandingValues,
} from './school-branding'
import './SchoolBrandingPage.css'

const steps = ['Identité', 'Logo et couleurs', 'Aperçu et validation']
const maxLogoBytes = 1024 * 1024

function valuesFrom(branding: SchoolBrandingValues): SchoolBrandingValues {
  return {
    display_name: branding.display_name,
    platform_name: branding.platform_name,
    logo_url: branding.logo_url,
    primary_color: branding.primary_color,
    accent_color: branding.accent_color,
  }
}

function readLogo(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) {
      reject(new Error('Choisissez un fichier PNG, JPEG ou WebP.'))
      return
    }
    if (file.size > maxLogoBytes) {
      reject(new Error('Le logo doit faire au maximum 1 Mo.'))
      return
    }
    const reader = new FileReader()
    reader.onerror = () => reject(new Error('Impossible de lire ce fichier.'))
    reader.onload = () => {
      const result = reader.result
      if (typeof result !== 'string') {
        reject(new Error('Impossible de lire ce fichier.'))
        return
      }
      const image = new Image()
      image.onload = () => resolve(result)
      image.onerror = () => reject(new Error('Ce fichier ne contient pas une image lisible.'))
      image.src = result
    }
    reader.readAsDataURL(file)
  })
}

function suggestLogoColors(url: string): Promise<{ primary_color: string, accent_color: string }> {
  return new Promise((resolve, reject) => {
    const image = new Image()
    image.onerror = () => reject(new Error('Impossible de lire les couleurs du logo.'))
    image.onload = () => {
      try {
        const canvas = document.createElement('canvas')
        canvas.width = 32
        canvas.height = 32
        const context = canvas.getContext('2d')
        if (!context) throw new Error('Aperçu indisponible.')
        context.drawImage(image, 0, 0, 32, 32)
        const pixels = context.getImageData(0, 0, 32, 32).data
        const counts = new Map<string, number>()
        for (let index = 0; index < pixels.length; index += 4) {
          const [r, g, b, alpha] = pixels.slice(index, index + 4)
          if (alpha < 180 || Math.max(r, g, b) - Math.min(r, g, b) < 35) continue
          const color = '#' + [r, g, b].map((channel) =>
            Math.min(255, Math.round(channel / 24) * 24).toString(16).padStart(2, '0'),
          ).join('').toUpperCase()
          counts.set(color, (counts.get(color) ?? 0) + 1)
        }
        const colors = [...counts.entries()].sort((a, b) => b[1] - a[1]).map(([color]) => color)
        if (!colors.length) throw new Error('Ce logo ne contient pas assez de couleurs. Choisissez une palette proposée.')
        const first = colors[0]
        const second = colors.find((color) => {
          const distance = [1, 3, 5].reduce((total, offset) =>
            total + Math.abs(parseInt(color.slice(offset, offset + 2), 16) - parseInt(first.slice(offset, offset + 2), 16)), 0)
          return distance >= 100
        })
        resolve({
          primary_color: readablePrimary(first),
          accent_color: second ?? mixHex(first, '#FFFFFF', 0.3),
        })
      } catch (error) {
        reject(error instanceof Error ? error : new Error('Impossible de lire les couleurs du logo.'))
      }
    }
    image.src = url
  })
}

function BrandingPreview({ values }: { values: SchoolBrandingValues }) {
  const name = values.display_name.trim() || 'Votre établissement'
  const platform = values.platform_name.trim() || 'Votre plateforme'
  return (
    <aside className="brand-preview" aria-label="Aperçu de la plateforme" style={schoolTheme(values)}>
      <div className="brand-preview__heading">
        <span>Aperçu en direct</span>
        <small>Visible dans votre espace</small>
      </div>
      <div className="brand-preview__window">
        <div className="brand-preview__side">
          <SchoolMark branding={{ ...values, display_name: name }} className="brand-preview__mark" />
          <strong>{name}</strong>
          <small>{platform}</small>
          <div className="brand-preview__nav">Tableau de bord</div>
          <div className="brand-preview__nav-muted">Scolarité</div>
        </div>
        <div className="brand-preview__content">
          <small>{platform}</small>
          <strong>Tableau de bord</strong>
          <div className="brand-preview__lines"><span /><span /><span /></div>
          <span className="brand-preview__button">Voir les détails</span>
        </div>
      </div>
      <p>Les changements apparaissent ici avant leur enregistrement.</p>
    </aside>
  )
}

export default function SchoolBrandingPage() {
  const { branding, status, refresh, acceptBranding } = useSchoolBranding()
  const [draft, setDraft] = useState<SchoolBrandingValues>(() => valuesFrom(branding))
  const [step, setStep] = useState(0)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [reading, setReading] = useState(false)

  useEffect(() => {
    if (status === 'ready') {
      setDraft(valuesFrom(branding))
    }
  }, [branding, status])

  const update = <K extends keyof SchoolBrandingValues>(key: K, value: SchoolBrandingValues[K]) => {
    setDraft((current) => ({ ...current, [key]: value }))
    setError('')
    setNotice('')
  }

  const identityValid = () => {
    if (!draft.display_name.trim() || !draft.platform_name.trim()) {
      setError('Renseignez le nom de l’établissement et celui de la plateforme.')
      return false
    }
    return true
  }

  const next = () => {
    setError('')
    if (!identityValid()) {
      setStep(0)
      return
    }
    setStep((current) => Math.min(current + 1, steps.length - 1))
  }

  const importLogo = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.currentTarget.files?.[0]
    event.currentTarget.value = ''
    if (!file) return
    setReading(true)
    setError('')
    try {
      update('logo_url', await readLogo(file))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Impossible de charger le logo.')
    } finally {
      setReading(false)
    }
  }

  const suggest = async () => {
    if (!draft.logo_url) return
    setReading(true)
    setError('')
    try {
      const colors = await suggestLogoColors(draft.logo_url)
      setDraft((current) => ({ ...current, ...colors }))
      setNotice('Couleurs suggérées à partir du logo. Vous pouvez les ajuster.')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Impossible de suggérer des couleurs.')
    } finally {
      setReading(false)
    }
  }

  const save = async () => {
    if (!identityValid()) {
      setStep(0)
      return
    }
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const saved = await saveSchoolBranding({
        ...draft, display_name: draft.display_name.trim(), platform_name: draft.platform_name.trim(),
      })
      acceptBranding(saved)
      setNotice('La personnalisation est enregistrée pour cet établissement.')
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Enregistrement impossible. Réessayez.')
    } finally {
      setBusy(false)
    }
  }

  const reset = () => {
    setDraft(valuesFrom(branding))
    setStep(0)
    setError('')
    setNotice('Les modifications non enregistrées ont été annulées.')
  }

  if (status === 'loading') return <p role="status">Chargement de la personnalisation…</p>
  if (status === 'error') {
    return (
      <section className="brand-wizard">
        <h1>Personnalisation de l’établissement</h1>
        <p role="alert">Impossible de charger la personnalisation de cet établissement.</p>
        <button type="button" onClick={refresh}>Réessayer</button>
      </section>
    )
  }

  return (
    <section className="brand-wizard">
      <header className="brand-wizard__header">
        <Link to="/app/setup">Retour à la mise en service</Link>
        <h1>Personnaliser votre établissement</h1>
        <p>Adaptez le nom, le logo et les couleurs de votre espace en trois étapes.</p>
      </header>

      <ol className="brand-wizard__steps" aria-label="Étapes de personnalisation">
        {steps.map((label, index) => (
          <li key={label} aria-current={index === step ? 'step' : undefined}
            className={index === step ? 'brand-wizard__step--current' : ''}>
            <span>{index < step ? <Icon name="check" size={15} /> : index + 1}</span>{label}
          </li>
        ))}
      </ol>

      <div className="brand-wizard__layout">
        <section className="brand-wizard__panel" aria-labelledby="brand-step-title">
          {step === 0 && (
            <>
              <p className="brand-wizard__eyebrow">Étape 1 sur 3</p>
              <h2 id="brand-step-title">Noms affichés</h2>
              <p>Ces noms apparaissent dans votre espace et dans le titre de la fenêtre.</p>
              <label htmlFor="brand-display-name">Nom de l’établissement</label>
              <input id="brand-display-name" value={draft.display_name} maxLength={160}
                onChange={(event) => update('display_name', event.target.value)} />
              <small>Exemple « Collège Saint-Joseph ».</small>
              <label htmlFor="brand-platform-name">Nom de la plateforme</label>
              <input id="brand-platform-name" value={draft.platform_name} maxLength={80}
                onChange={(event) => update('platform_name', event.target.value)} />
              <small>Gardez EduNova ou choisissez le nom de votre portail.</small>
            </>
          )}
          {step === 1 && (
            <>
              <p className="brand-wizard__eyebrow">Étape 2 sur 3</p>
              <h2 id="brand-step-title">Logo et couleurs</h2>
              <p>Importez votre logo puis choisissez une palette adaptée à votre établissement.</p>
              <label htmlFor="brand-logo">Importer un logo</label>
              <input id="brand-logo" type="file" accept="image/png,image/jpeg,image/webp"
                disabled={reading} onChange={(event) => void importLogo(event)} />
              <small>PNG, JPEG ou WebP, 1 Mo maximum. Un logo carré fonctionne bien.</small>
              {draft.logo_url && (
                <div className="brand-wizard__inline-actions">
                  <button type="button" onClick={() => update('logo_url', null)} disabled={reading}>Retirer le logo</button>
                  {draft.logo_url.startsWith('data:') && (
                    <button type="button" onClick={() => void suggest()} disabled={reading}>Suggérer les couleurs du logo</button>
                  )}
                </div>
              )}
              <fieldset>
                <legend>Palettes proposées</legend>
                <div className="brand-wizard__palettes">
                  {schoolPalettes.map((palette) => (
                    <button type="button" key={palette.name}
                      aria-pressed={draft.primary_color === palette.primary_color && draft.accent_color === palette.accent_color}
                      onClick={() => {
                        setDraft((current) => ({ ...current, primary_color: palette.primary_color, accent_color: palette.accent_color }))
                        setNotice('')
                      }}>
                      <span style={{ background: palette.primary_color }} />
                      <span style={{ background: palette.accent_color }} />
                      {palette.name}
                    </button>
                  ))}
                </div>
              </fieldset>
              <div className="brand-wizard__colors">
                <label>Couleur principale
                  <input type="color" value={draft.primary_color}
                    onChange={(event) => update('primary_color', event.target.value.toUpperCase())} />
                </label>
                <label>Couleur d’accent
                  <input type="color" value={draft.accent_color}
                    onChange={(event) => update('accent_color', event.target.value.toUpperCase())} />
                </label>
              </div>
              <small>Les boutons utilisent une nuance assombrie si nécessaire pour rester lisibles.</small>
            </>
          )}
          {step === 2 && (
            <>
              <p className="brand-wizard__eyebrow">Étape 3 sur 3</p>
              <h2 id="brand-step-title">Vérifier et enregistrer</h2>
              <p>Vérifiez l’aperçu. L’enregistrement s’appliquera à cet établissement.</p>
              <dl className="brand-wizard__summary">
                <div><dt>Établissement</dt><dd>{draft.display_name}</dd></div>
                <div><dt>Plateforme</dt><dd>{draft.platform_name}</dd></div>
                <div><dt>Logo</dt><dd>{draft.logo_url ? 'Ajouté' : 'Initiales de l’établissement'}</dd></div>
                <div><dt>Couleurs</dt><dd>{draft.primary_color} · {draft.accent_color}</dd></div>
              </dl>
            </>
          )}
          {error && <p className="brand-wizard__error" role="alert">{error}</p>}
          {notice && <p className="brand-wizard__notice" role="status">{notice}</p>}
          <div className="brand-wizard__actions">
            <button type="button" onClick={reset} disabled={busy || reading}>Annuler les modifications</button>
            <div>
              {step > 0 && <button type="button" onClick={() => { setStep(step - 1); setError('') }} disabled={busy || reading}>Retour</button>}
              {step < 2
                ? <button className="brand-wizard__primary" type="button" onClick={next} disabled={reading}>Continuer</button>
                : <button className="brand-wizard__primary" type="button" onClick={() => void save()} disabled={busy || reading}>
                    {busy ? 'Enregistrement…' : 'Enregistrer'}
                  </button>}
            </div>
          </div>
        </section>
        <BrandingPreview values={draft} />
      </div>
    </section>
  )
}

