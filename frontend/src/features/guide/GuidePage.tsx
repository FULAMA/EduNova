import { Icon } from '../../shared/components/Icon'
import { useMemo, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useCurrentUser } from '../auth/components/useCurrentUser'
import { useSchoolBranding } from '../setup/school-branding'
import { getGuideForPath, getVisibleGuides } from './guide-content'
import './GuidePage.css'
const ROLE_LABELS: Record<string,string> = { ADMIN:'Administrateur', DIRECTION:'Direction', ACCOUNTANT:'Comptable', CASHIER:'Caissier', PROF:'Enseignant', TEACHER:'Enseignant', PARENT:'Parent', STUDENT:'Élève' }
export default function GuidePage() {
  const { branding } = useSchoolBranding()
  const user = useCurrentUser()
  const location = useLocation()
  const navigate = useNavigate()
  const [search,setSearch] = useState('')
  const articles = getVisibleGuides(user.role)
  const guideSourcePath = (location.state as { from?: string } | null)?.from ?? location.pathname
  const current = getGuideForPath(guideSourcePath,user.role)
  const filtered = useMemo(() => {
    const query = search.trim().toLocaleLowerCase()
    if (!query) return articles
    return articles.filter((article) => [article.title,article.summary,...article.steps].join(' ').toLocaleLowerCase().includes(query))
  },[articles,search])
  return <section className="guide-page" aria-labelledby="guide-page-title">
    <header className="guide-page__hero">
      <p className="guide-page__eyebrow">CENTRE D’APPRENTISSAGE EDUNOVA</p>
      <h1 id="guide-page-title">Comment utiliser {branding.platform_name}</h1>
      <p>Des explications pratiques, adaptées à votre rôle de {ROLE_LABELS[user.role] ?? user.role}. Chaque guide décrit les étapes, le résultat attendu et les précautions utiles.</p>
      <button type="button" className="guide-page__tour-button" onClick={() => { window.dispatchEvent(new Event('edunova:replay-tour')); navigate('/app') }}>Revoir le parcours de découverte</button>
      <label className="guide-page__search"><span>Rechercher une aide</span><input value={search} onChange={(event)=>setSearch(event.target.value)} placeholder="Ex. : inscription, paiement, présence…" /></label>
    </header>
    {current ? <section className="guide-page__context" aria-labelledby="guide-context-title">
      <div className="guide-page__section-heading"><div><p className="guide-page__eyebrow">AIDE CONTEXTUELLE</p><h2 id="guide-context-title">Vous êtes dans : {current.title}</h2></div><span className="guide-page__context-tag">Écran actuel</span></div>
      <p>{current.summary}</p><ol className="guide-page__steps">{current.steps.map((step)=><li key={step}>{step}</li>)}</ol>
      <p className="guide-page__expected"><strong>Résultat attendu :</strong> {current.expected}</p>
      {current.warning ? <p className="guide-page__warning"><strong>Point de vigilance :</strong> {current.warning}</p> : null}
      <Link className="guide-page__return" to={current.path}>Retourner à cet écran</Link>
    </section> : <section className="guide-page__context guide-page__context--intro"><p className="guide-page__eyebrow">VOTRE PARCOURS</p><h2>Commencez par les opérations essentielles</h2><p>Choisissez un guide ci-dessous. Les rubriques proposées sont filtrées selon votre rôle. Les accès restent liés aux droits de votre compte.</p></section>}
    <div className="guide-page__section-heading"><div><p className="guide-page__eyebrow">BIBLIOTHÈQUE D’AIDE</p><h2>Guides disponibles pour votre rôle</h2></div><span className="guide-page__count">{filtered.length} guide(s)</span></div>
    {filtered.length ? <div className="guide-page__grid">{filtered.map((article)=><article className="guide-page__card" key={article.id}><h3>{article.title}</h3><p>{article.summary}</p><Link to={article.path}>Consulter le guide <Icon name="arrow-right" size={15} /></Link></article>)}</div> : <p className="guide-page__empty">Aucun guide ne correspond à cette recherche.</p>}
    <footer className="guide-page__footer"><strong>Une information ne correspond pas à votre écran ?</strong><span>Les guides décrivent les fonctionnalités disponibles dans cette version. Si une action n’apparaît pas, votre rôle ou la configuration de l’établissement peut ne pas l’autoriser.</span></footer>
  </section>
}
