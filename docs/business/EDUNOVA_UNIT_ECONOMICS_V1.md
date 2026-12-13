# EduNova — Modèle de coûts et économie unitaire V1

> **Statut :** modèle de calcul et hypothèses à mesurer. Aucun tarif concurrent, devis fournisseur, coût réel d'hébergement ou prix de vente n'est présenté comme vérifié. Aucun prix commercial n'est ratifié.

## 1. Objectif

Déterminer si EduNova peut être vendu et opéré durablement par établissement, en RDC d'abord, sans confondre chiffre d'affaires, marge brute, trésorerie et bénéfice net.

L'unité économique principale est **un établissement actif par mois**. Les élèves actifs, utilisateurs, stockage et volumes de transactions sont des facteurs de coût et de support.

## 2. Structure des coûts

| Poste | Nature | Driver à mesurer | Source de mesure |
|---|---|---|---|
| Hébergement API/frontend | Fixe + variable | CPU, RAM, disponibilité, requêtes | métriques fournisseur et logs |
| Base de données | Fixe + variable | taille, connexions, sauvegardes, I/O | métriques DB |
| Stockage fichiers | Variable | PDF, pièces jointes, exports | volume réel par tenant |
| Sauvegardes / reprise | Fixe + variable | fréquence, rétention, taille | journaux backup + tests restauration |
| Emails transactionnels | Variable | emails envoyés | compteur fournisseur |
| SMS / WhatsApp | Variable | messages livrés, pays, opérateur | devis et factures fournisseur |
| IA pédagogique | Variable | tokens, appels, modèle, retries | consommation par fonctionnalité |
| Paiement / encaissement | Variable | transactions, frais, remboursements | tarifs contractuels vérifiés |
| Onboarding | Coût ponctuel | heures de configuration/import/formation | feuille de temps |
| Support client | Fixe + variable | tickets, appels, temps de résolution | CRM/support |
| Développement / maintenance | Fixe | heures ingénierie, QA, sécurité | suivi temps et release |
| Commercial | Variable | prospection, démonstrations, commissions | CRM + dépenses |
| Conformité / juridique | Fixe ou ponctuel | conseil, contrats, protection des mineurs | devis validés |

## 3. Formules de pilotage

Variables mensuelles :
- (N) = nombre d'établissements payants actifs.
- (R_i) = revenu récurrent encaissable du tenant (i), hors taxes et remboursements.
- (C_{infra,i}) = infrastructure variable imputable au tenant (i).
- (C_{msg,i}) = emails/SMS/WhatsApp.
- (C_{IA,i}) = coût IA.
- (C_{support,i}) = coût du support attribuable.
- (C_{payment,i}) = frais de paiement/encaissement.
- (C_{onboarding,i}) = coût d'intégration initial, amorti sur une période définie.
- (F) = coûts fixes mensuels de l'entreprise.

**Revenu récurrent mensuel (MRR)**  
[
MRR = \sum_{i=1}^{N} R_i
]

**Marge contributive par établissement**  
[
MC_i = R_i - (C_{infra,i}+C_{msg,i}+C_{IA,i}+C_{support,i}+C_{payment,i})
]

**Marge contributive agrégée**  
[
MC = \sum_{i=1}^{N} MC_i
]

**Résultat opérationnel simplifié**  
[
RO = MC - F
]

**Seuil de rentabilité en établissements** (si la contribution moyenne est positive et suffisamment homogène)  
[
N_{BE} = \left\lceil \frac{F}{\overline{MC}} \right\rceil
]

**Coût d'acquisition client (CAC)**  
[
CAC = \frac{Dépenses\ commerciales\ et\ marketing\ attribuables}{Nouveaux\ clients\ payants}
]

**Délai de récupération du CAC**  
[
Payback = \frac{CAC}{Contribution\ mensuelle\ moyenne\ par\ nouveau\ tenant}
]

Ne pas utiliser le MRR facturé comme revenu encaissé. Suivre séparément facturé, encaissé, impayé, remboursé et revenu reconnu.

## 4. Scénarios à construire après collecte des données

| Scénario | Hypothèse de volume | Hypothèse de service | Question à trancher |
|---|---|---|---|
| Pilote assisté | Très peu d'établissements | Support humain fort, onboarding manuel | Le problème est-il réel et le produit utilisable ? |
| Standard | Plusieurs établissements, usage régulier | Formation initiale + support borné | Le coût de support reste-t-il soutenable ? |
| Croissance | Hausse des élèves, fichiers et appels | Automatisation du support et observabilité | La marge augmente-t-elle avec le volume ? |
| Réseau / groupe | Plusieurs établissements liés | Gouvernance, consolidation et droits renforcés | Le multi-établissement crée-t-il une valeur payante ? |

Ne pas attribuer de montant fictif à ces scénarios. Remplir les drivers à partir de tests de charge, factures, devis datés et journaux d'utilisation.

## 5. Hypothèses commerciales à tester

1. Qui paie réellement : promoteur, direction, réseau scolaire ou partenaire ?
2. Le prix est-il calculé par établissement, tranche d'élèves, module ou combinaison ?
3. L'onboarding/import initial est-il inclus ou facturé séparément ?
4. Le support WhatsApp/téléphone est-il inclus, limité ou facturé ?
5. Le pilote gratuit a-t-il une durée et un périmètre précis ?
6. Quel est le coût de migration depuis les registres papier ou fichiers Excel ?
7. Quelle est la saisonnalité de trésorerie liée aux inscriptions et frais scolaires ?
8. Le client accepte-t-il le paiement USD, CDF, ou les deux ? Les devises doivent rester séparées dans le système comptable.

## 6. Politique d'offre à tester (sans tarifs)

- **Essentiel :** dossiers élèves, inscriptions, classes, présences et tableaux de bord de base.
- **Gestion :** finances, reçus, rapports et workflow de validation.
- **Réseau :** consolidation multi-établissements, support renforcé et contrôles supplémentaires.
- **Services ponctuels :** migration, configuration, formation et accompagnement.

Ce découpage est une hypothèse de packaging. Il faut vérifier que chaque palier correspond à une volonté de payer et à un coût de service distincts. Ne pas multiplier les modules avant d'avoir prouvé l'adoption des parcours fondamentaux.

## 7. Données à collecter pendant le pilote

Par établissement et par mois :
- nombre d'élèves actifs, utilisateurs actifs et connexions ;
- nombre de dossiers, présences, bulletins, paiements et reçus ;
- stockage et sauvegardes consommés ;
- appels IA et tokens par fonction ;
- messages envoyés et coût réel ;
- tickets support, durée et cause ;
- heures d'onboarding/formation ;
- factures, encaissements, retards et remboursements ;
- temps économisé et erreurs évitées, mesurés avant/après.

## 8. Règles de décision

- Ne pas vendre un plan dont le coût variable maximal peut dépasser son revenu.
- Ne pas promettre du support illimité sans mesurer sa charge.
- Ne pas inclure des SMS/WhatsApp/IA coûteux sans quota, contrôle et transparence.
- Ne pas calculer le CAC avec du temps bénévole oublié : valoriser le temps commercial.
- Ne pas confondre argent reçu en avance et bénéfice.
- Ne pas décider d'un prix définitif avant au moins un pilote payant ou un engagement écrit crédible.

## 9. Critère de validation

Le modèle est exploitable lorsqu'il contient, pour chaque poste significatif :
1. une source datée (facture, devis ou métrique) ;
2. une unité de mesure ;
3. un driver par établissement ;
4. une hypothèse basse / centrale / haute ;
5. un propriétaire de la donnée ;
6. une date de révision.

