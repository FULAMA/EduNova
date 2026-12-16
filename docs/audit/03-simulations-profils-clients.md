# Phase 3 — Simulations de 12 profils clients (analyse statique)

Date : 2026-12-14.
**Important :** ces simulations sont des walkthroughs statiques des routes, use cases et écrans. Aucun compte client réel ni jeu de données de démonstration complet n'a été utilisé. Les résultats sont donc des niveaux de préparation, pas des tests d'acceptation.

| Profil | Parcours évalué | État statique | Friction / risque principal | Niveau |
|---|---|---|---|---:|
| A — École primaire, 300 élèves | importer → classes → présence → notes → bulletins → parent | Partiel : import et cœur académique présents ; UI de présence par élève et portails incomplets | Import limité à cinq champs ; saisie de présence coûteuse ; parcours de masse non exécuté | 2 |
| B — Secondaire, 1 500 élèves | options → affectations → notes → délibérations → proclamation | Partiel : matières/options, dossiers, délibérations et bulletins présents | Charge 1 500 élèves, barèmes et classement nationaux non validés | 2 |
| C — Complexe multi-sites | campus → personnels → droits → consolidation | Non démontré | Aucun concept campus explicite identifié ; reporting multi-site non démontré | 1 |
| D — École conventionnée | config cycles/nomenclature → calendrier → bulletin conforme | Partiel | Configuration nationale, modèles officiels et variations conventionnées non prouvés | 1 |
| E — Direction | valider notes → délibérer → publier bulletin → auditer | Parcours backend présent | Tests spécialisés de concurrence ; UI complète et traitement massif non exécutés | 2 |
| F — Secrétariat | inscription → réinscription → transfert → archives | Partiel | API Enrollment existe mais l'écran consulté gère surtout années/affectations ; import dossier limité | 2 |
| G — Comptable | catalogue frais → charges → paiement → reçu → impayés | Partiel avancé | Paiements et contre-écritures présents ; comptabilité générale, dépenses et rapprochement absents/non démontrés | 2 |
| H — Caissier | consulter solde → encaisser → reçu → clôturer caisse | Partiel | Le rôle CASHIER peut consulter/encaisser selon routes, mais clôture de caisse et rapprochement ne sont pas démontrés | 1 |
| I — Enseignant | affectations → classes → notes → présences → devoirs | Incomplet | Le portail web consulté ne présente que les affectations ; pas de saisie pédagogique quotidienne visible | 1 |
| J — Parent de 3 enfants | enfants → notes → bulletins → présences → frais → messages | Partiel | API de rattachement sécurisé et bulletins présents ; écran n'expose que bulletins, autres modules absents | 2 |
| K — Élève réseau faible | connexion → résultats → bulletins → présences → horaires | Partiel | API profil/notes/présence et PDF ; offline/synchronisation et horaires non validés | 1 |
| L — Opérateur SaaS | créer école → essai → plan → paiement → quotas → suspension/support | Non démontré | Tenant/membership existe, mais plan/abonnement/facturation plateforme et back-office opérateur non identifiés | 0 |

## Résultats détaillés

### A / B — Exploitation scolaire
Le socle académique est réel : élèves, classes, matières, années, périodes, notes, dossiers, délibérations et bulletins. La rupture se situe dans la préparation des données et l'ergonomie des opérations de masse. Les tests d'intégration existent, mais aucune simulation de rentrée complète n'a été jouée avec un fichier Excel de 300/1 500 élèves.

### C / D — Adaptation établissement
Le tenant est la frontière de sécurité, pas une preuve de multi-campus. Les cycles et matières peuvent être structurés, mais les règles nationales et modèles de bulletins doivent être démontrés par profils de configuration, jeux de référence et validation terrain.

### E / F — Direction et secrétariat
Les routes de délibération imposent expected_version et retournent 409 en conflit. Les routes d'inscription distinguent transfert, retrait et diplomation. L'écran d'affectation annuelle ne prouve pas que les opérations d'inscription sont accessibles et compréhensibles par un secrétaire.

### G / H — Finance
Le modèle couvre frais, charges, paiements idempotents, soldes multi-devises, reçus et correction par contre-écriture. Une caisse exploitable requiert encore ouverture/fermeture, comptage, rapprochement, dépenses et séparation claire des rôles.

### I / J / K — Enseignants, parents, élèves
Le portail parent vérifie le rattachement avant exposition des données ; l'espace enseignant est trop mince pour constituer un poste de travail pédagogique. Les documents offline-first ne remplacent pas des tests de synchronisation réels.

### L — SaaS
La gestion de tenants ne suffit pas à commercialiser un SaaS. Il manque une démonstration d'essai, abonnement, facturation, quotas, suspension automatique, support, export et suppression contrôlée.

## Tests d'acceptation obligatoires avant pilote

- Import de 300 et 1 500 élèves, avec doublons, lignes erronées et reprise.
- Saisie des notes et présences d'une classe entière sur téléphone et ordinateur.
- Délibération concurrente de 500 élèves et publication de bulletins PDF en lot.
- Paiement partiel, paiement dupliqué, correction, remboursement/contre-écriture et clôture de caisse.
- Parent multi-enfants avec tentatives IDOR sur un enfant non associé.
- Rôles contradictoires entre rôle global user et rôle membership du tenant.
- Coupure réseau pendant saisie, reconnexion et résolution de conflits.
- Sauvegarde, restauration et export complet d'un tenant.
- Expiration d'essai et impayé SaaS, avec suspension et réactivation.
