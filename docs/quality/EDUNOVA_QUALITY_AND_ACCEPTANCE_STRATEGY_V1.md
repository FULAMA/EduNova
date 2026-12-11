# EduNova — Stratégie qualité et critères d'acceptation V1

**Statut :** plan proposé. Les tests cités ne sont pas tous implémentés ou exécutés.

## 1. Pyramide de tests
- Unitaires : invariants domaine, calculs, transitions d'état, composants, validation.
- Intégration : API et base isolée, transactions, rollback, tenant, permissions, fichiers.
- E2E : parcours par rôle, authentification, inscription, présence, notes, bulletins, caisse et portails.
- Exploratoires : tâches sans guidage, erreurs, hésitations, demandes d'aide, appareils modestes et réseau instable.

## 2. Gates qualité

| Gate | Condition | Blocage |
|---|---|---|
| G0 Contrats | Règles et schémas documentés, migrations réversibles | Contrat ambigu |
| G1 Fonctionnel | Critères P0 satisfaits | Workflow P0 non validé |
| G2 Sécurité | RBAC négatif, tenant, secrets et audit | Toute fuite ou accès indu |
| G3 Données | Transactions, sauvegarde et restauration testées | Perte ou corruption |
| G4 UX | Tâches critiques comprises, erreurs récupérables | Échec utilisateur répété |
| G5 Performance | Mesures sur appareils/réseaux pilotes | Ressources incompatibles |
| G6 Exploitation | Logs, supervision, support et rollback | Incident non détectable |
| G7 Pilote | Accord établissement et critères de sortie | Pas de responsable ou d'accord |

## 3. Scénarios E2E prioritaires

| ID | Rôle | Scénario | Assertion |
|---|---|---|---|
| E2E-01 | ADMIN | Configurer établissement | Tenant isolé, année explicite |
| E2E-02 | Secrétariat | Créer élève | Validation, doublon contrôlé |
| E2E-03 | Secrétariat | Inscrire élève | Inscription cohérente |
| E2E-04 | Enseignant | Appel de classe affectée | Roster exact, refus hors affectation |
| E2E-05 | Enseignant | Saisir note | Périmètre matière/classe |
| E2E-06 | Direction | Publier résultats | Saisie séparée de validation |
| E2E-07 | Caissier | Paiement partiel | Devise, reçu et idempotence |
| E2E-08 | Comptable | Corriger opération | Trace et compensation |
| E2E-09 | Parent | Lire bulletin enfant | Aucun accès à un autre enfant |
| E2E-10 | Élève | Lire résultats | Données publiées seulement |
| E2E-11 | Tous | Changer tenant | Aucune fuite du tenant précédent |
| E2E-12 | Tous | Session révoquée | Accès refusé |

## 4. Accessibilité et utilisabilité
Mesurer navigation clavier, focus visible, libellés accessibles, ordre logique, contraste WCAG 2.2 AA autant que possible, erreurs associées aux champs, formulaires progressifs, sauvegarde explicite, cibles tactiles et états non communiqués uniquement par couleur.

Ne pas déclarer de score UX avant tests utilisateurs. Mesurer réussite, temps, erreurs, aides et confiance. SUS peut compléter l'analyse.

## 5. Performance et résilience
Mesurer sur appareils et réseaux pilotes : chargement initial, navigation, API p50/p95, volume transféré, mémoire, batterie, génération de documents, double soumission et reprise après timeout. Définir les SLO après collecte d'une baseline.

## 6. Sécurité
SAST, dépendances, secrets et configuration en CI ; tests d'autorisation négatifs ; isolation tenant ; limitation de débit ; validation des fichiers importés ; sauvegarde chiffrée et restauration ; minimisation des données ; procédure incident et révocation de sessions.

## 7. Environnements et données
- Tests sur bases jetables.
- Jamais de base production dans CI.
- Fixtures synthétiques.
- Tests de migration et stratégie rollback.
- Vérifier que edunova.db et edunova_dev.db ne sont ni supprimées ni réinitialisées.
- Séparer dev, test, staging et production.

## 8. Definition of Done
Une fonctionnalité est terminée si besoin et décision sont tracés, critères satisfaits, API/UI cohérentes, permissions et tests négatifs passants, erreurs/audit/idempotence traités, tests automatisés réussis, documentation mise à jour, UX validée pour les parcours critiques et rollback documenté si nécessaire.

## 9. Rapport de validation
Pour chaque release publier commit, environnement, appareils, suites et résultats, tests non exécutés, défauts par sévérité, décisions non ratifiées, résultat de restauration et décision Go/No-Go avec responsable.

Une CI verte prouve les contrôles automatisés exécutés ; elle ne prouve pas à elle seule l'acceptation métier, la conformité juridique ou l'utilisabilité terrain.