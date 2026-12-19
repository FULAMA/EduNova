import { Link, useParams } from 'react-router-dom'
import { PageHeader } from '../../../shared/components/PageHeader/PageHeader'
import './PreviewRolePortals.css'

type RoleKey = 'parent' | 'prof' | 'accountant' | 'cashier'

const roles: { id: RoleKey; label: string; title: string; description: string }[] = [
  { id: 'parent', label: 'Parent', title: 'Espace famille', description: 'Un suivi clair de la scolarité, des documents et des paiements des enfants.' },
  { id: 'prof', label: 'Professeur', title: 'Espace enseignant', description: 'Les classes, présences et évaluations regroupées dans un espace de travail.' },
  { id: 'accountant', label: 'Comptable', title: 'Pilotage comptable', description: 'Une vue consolidée des frais, encaissements, créances et rapprochements.' },
  { id: 'cashier', label: 'Caissier', title: 'Caisse et encaissements', description: 'Un parcours rapide et contrôlé pour enregistrer les paiements et délivrer les reçus.' },
]

const data: Record<RoleKey, {
  metrics: { label: string; value: string; detail: string }[]
  sections: { title: string; description: string; rows: { primary: string; secondary: string; status: string }[] }[]
  actions: string[]
}> = {
  parent: {
    metrics: [
      { label: 'Enfants suivis', value: '2', detail: 'Dossiers associés' },
      { label: 'Présence ce mois', value: '96 %', detail: 'Sur les deux enfants' },
      { label: 'Frais à payer', value: '125 $', detail: 'Solde indicatif' },
      { label: 'Nouveaux documents', value: '1', detail: 'Bulletin disponible' },
    ],
    sections: [
      { title: 'Mes enfants', description: 'Accès aux informations de chaque enfant associé au compte.', rows: [
        { primary: 'Mwamba Grâce', secondary: '4e année · Primaire', status: 'Actif' },
        { primary: 'Mwamba David', secondary: '2e année · Secondaire', status: 'Actif' },
      ] },
      { title: 'Derniers documents', description: 'Bulletins officiels et demandes de documents.', rows: [
        { primary: 'Bulletin du 1er trimestre', secondary: 'Mwamba Grâce · Publié le 12/12/2026', status: 'Disponible' },
        { primary: 'Attestation de fréquentation', secondary: 'Demande envoyée · 14/12/2026', status: 'En traitement' },
      ] },
    ],
    actions: ['Consulter les résultats', 'Suivre les présences', 'Payer les frais scolaires', 'Demander un document'],
  },
  prof: {
    metrics: [
      { label: 'Classes attribuées', value: '3', detail: 'Année scolaire 2026–2027' },
      { label: 'Élèves suivis', value: '86', detail: 'Toutes les classes' },
      { label: 'Notes à saisir', value: '18', detail: 'Période en cours' },
      { label: 'Présences du jour', value: '92 %', detail: 'Données de démonstration' },
    ],
    sections: [
      { title: 'Mes affectations', description: 'Uniquement les classes et matières attribuées à votre compte.', rows: [
        { primary: '4e A · Mathématiques', secondary: '28 élèves · 2026–2027', status: 'Affecté' },
        { primary: '3e B · Mathématiques', secondary: '30 élèves · 2026–2027', status: 'Affecté' },
        { primary: '2e A · Informatique', secondary: '28 élèves · 2026–2027', status: 'Affecté' },
      ] },
      { title: 'Travail à terminer', description: 'Les actions pédagogiques en attente de votre intervention.', rows: [
        { primary: 'Saisie des moyennes · 4e A', secondary: 'Échéance : 18/12/2026', status: 'À faire' },
        { primary: 'Présences · 3e B', secondary: 'Séance du jour', status: 'À confirmer' },
      ] },
    ],
    actions: ['Faire l’appel', 'Saisir les notes', 'Consulter le carnet de notes', 'Suivre les élèves en difficulté'],
  },
  accountant: {
    metrics: [
      { label: 'Montant encaissé', value: '8 450 $', detail: 'Mois en cours · fictif' },
      { label: 'Créances ouvertes', value: '3 280 $', detail: 'USD uniquement' },
      { label: 'Paiements à vérifier', value: '12', detail: 'Rapprochement requis' },
      { label: 'Échéances proches', value: '46', detail: 'Dans les 30 jours' },
    ],
    sections: [
      { title: 'Suivi des encaissements', description: 'Vue de contrôle par période et par devise, sans conversion implicite.', rows: [
        { primary: 'Frais scolaires · USD', secondary: '6 200 $ encaissés', status: 'À jour' },
        { primary: 'Frais scolaires · CDF', secondary: '4 850 000 CDF encaissés', status: 'À jour' },
      ] },
      { title: 'Contrôles et rapprochements', description: 'Écarts détectés à examiner avant validation humaine.', rows: [
        { primary: 'Import Mobile Money · Lot DEMO-014', secondary: '3 lignes sans correspondance exacte', status: 'À vérifier' },
        { primary: 'Références de reçus', secondary: '2 références potentiellement dupliquées', status: 'Alerte' },
      ] },
    ],
    actions: ['Consulter les frais et créances', 'Enregistrer un paiement', 'Corriger un paiement avec motif', 'Importer un relevé CSV', 'Consulter les rapports financiers'],
  },
  cashier: {
    metrics: [
      { label: 'Encaissements du jour', value: '34', detail: 'Démonstration' },
      { label: 'Total encaissé', value: '485 $', detail: 'USD · journée fictive' },
      { label: 'Reçus émis', value: '34', detail: 'Historique de caisse' },
      { label: 'Opérations en attente', value: '2', detail: 'À contrôler' },
    ],
    sections: [
      { title: 'Encaissement rapide', description: 'Le caissier recherche un élève, vérifie les frais ouverts, puis enregistre le règlement.', rows: [
        { primary: 'Recherche par matricule ou nom', secondary: 'Sélectionner un élève avant toute opération', status: 'Étape 1' },
        { primary: 'Vérifier le montant et la devise', secondary: 'Aucun mélange USD / CDF', status: 'Étape 2' },
        { primary: 'Confirmer et éditer le reçu', secondary: 'Référence unique et historique traçable', status: 'Étape 3' },
      ] },
      { title: 'Dernières opérations', description: 'Historique de caisse de démonstration.', rows: [
        { primary: 'REÇU-DEMO-034 · Mwamba Grâce', secondary: '75 USD · 16/12/2026', status: 'Confirmé' },
        { primary: 'REÇU-DEMO-033 · Ilunga Patrick', secondary: '40 000 CDF · 16/12/2026', status: 'Confirmé' },
      ] },
    ],
    actions: ['Rechercher un élève', 'Enregistrer un encaissement', 'Imprimer un reçu', 'Consulter ma caisse'],
  },
}

export function PreviewRolePortals() {
  const { role: rawRole } = useParams()
  const role: RoleKey = roles.some((item) => item.id === rawRole) ? rawRole as RoleKey : 'parent'
  const current = roles.find((item) => item.id === role)!
  const view = data[role]

  return (
    <section className="preview-roles">
      <div className="preview-roles__notice" role="status">
        <strong>Prévisualisation fonctionnelle de l’interface</strong>
        <span>Données entièrement fictives. Aucun paiement, changement scolaire ou appel API n’est effectué.</span>
      </div>
      <nav className="preview-roles__tabs" aria-label="Choisir un portail">
        {roles.map((item) => (
          <Link key={item.id} to={`/preview/portails/${item.id}`} aria-current={role === item.id ? 'page' : undefined}>
            {item.label}
          </Link>
        ))}
      </nav>
      <PageHeader eyebrow={`EduNova · ${current.label}`} title={current.title} description={current.description} />
      <div className="preview-roles__metrics">
        {view.metrics.map((metric) => (
          <article className="preview-roles__metric" key={metric.label}>
            <span>{metric.label}</span><strong>{metric.value}</strong><small>{metric.detail}</small>
          </article>
        ))}
      </div>
      <div className="preview-roles__columns">
        <div className="preview-roles__main">
          {view.sections.map((section) => (
            <section className="preview-roles__panel" key={section.title}>
              <header><h2>{section.title}</h2><p>{section.description}</p></header>
              <ul>
                {section.rows.map((row) => (
                  <li key={row.primary}>
                    <div><strong>{row.primary}</strong><span>{row.secondary}</span></div>
                    <small>{row.status}</small>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
        <aside className="preview-roles__panel preview-roles__actions">
          <h2>Actions rapides</h2>
          {view.actions.map((action) => <button type="button" key={action} disabled>{action}</button>)}
          <p>Les actions sont désactivées dans ce mode de visualisation.</p>
        </aside>
      </div>
    </section>
  )
}

export default PreviewRolePortals
