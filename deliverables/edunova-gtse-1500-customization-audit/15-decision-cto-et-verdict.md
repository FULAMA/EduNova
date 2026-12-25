# Décision CTO — audit de personnalisation

Date : 2026-12-25.

## Verdict : NOT ENOUGH EVIDENCE

Le dépôt prouve statiquement que des capacités de configuration existent déjà : branding tenant-scoped, configuration académique versionnée, frais structurés/versionnés, permissions/délégations et constructeur limité de modules/fiches personnalisés. Cela ne suffit pas à répondre PASS à « une école personnalise réellement EduNova, sans développeur, de manière simple, sûre et réversible ». Aucun test, parcours navigateur, UAT, mesure d'usage, restore ou compatibilité post-release n'a été exécuté/observé dans cette mission.

## Réponses sans ambiguïté

1. Sans développeur : partiellement possible pour des tâches ciblées; preuve d'autonomie complète absente.
2. Personnalisations les plus concrètes dans le code : profil/logo, structures scolaires, policy académique draft/version/activation, catalogue de frais, module annexe et records.
3. Seulement documentés ou non identifiés : builders de workflow, reporting, dashboard, documents, notification rules, API/webhook tenant; registry global, compatibilité/restore de configs.
4. Dangers principaux : changements de barème/frais sans simulation d'effet, données sensibles dans champs libres, modification concurrente, publication de config incompatible et confusion config annexe vs champ cœur.
5. Version/restore : versionnement local pour academic/fee et snapshots documents; système général de restauration non prouvé. Archivé policy non réactivable; procédure recommandée = nouvelle version.
6. Mises à jour : migrations DB existent; migration de schéma config custom, détection par tenant et rapports de compatibilité non identifiés.
7. Anti-fork : extension typée, catalogue de capacités, config versionnée, migration fournie; jamais scripts par école.
8. Invariants : authz serveur, tenant, transactions, snapshots et permissions; il faut tests adverses et audit cohérent sur chaque builder.
9. UX : séparer mode quotidien/configuration/avancé, assistants par tâche, détails avancés derrière choix; mesurer avec enseignants/secrétariat/parents et admins.
10. Priorités : contrats version/publication/audit et previews sûres d'abord; builders avancés après preuve de demande et garde-fous.

## Score complémentaire proposé

Dimension « Personnalisation guidée et autonomie des établissements », poids recommandé 5/100 par redistribution de cinq points de la grille originale selon 11. Aucun niveau ni score actuel attribué.

## Conditions préalables à toute implémentation

- Valider le backlog et le propriétaire de chaque configuration; fermer les règles métier, légales et D1/D2.
- Signer la matrice d'accès/create/edit/review/publish/export/restore et traiter révocation/concurrence.
- Accepter l'architecture de 13 après analyse transactionnelle et compatibilité DB.
- Autoriser une mission distincte pour tests dynamiques sur environnement jetable.
- Établir critères PASS, preuves, rollback, données synthétiques et plan de release.

## État Git et protections

HEAD initial : 99e802968b82505cfd439fe55d99d4717a8db42a. Branche initiale : codex/adr-002-003-004-implementation. Vérifiés à la clôture : mêmes HEAD et branche; aucun changement suivi ou staged. Le commit 99e8029 est resté intact.

Nouveaux fichiers créés exclusivement sous deliverables/edunova-gtse-1500-customization-audit :

1. 01-cadrage-et-perimetre.md
2. 02-inventaire-capacites-existantes.md
3. 03-analyse-architecture-configuration.md
4. 04-audit-personnalisation-academique.md
5. 05-audit-personnalisation-financiere-rh.md
6. 06-audit-ux-et-constructeurs.md
7. 07-gouvernance-versionnement-rollback.md
8. 08-securite-et-isolation-tenant.md
9. 09-compatibilite-evolutivite-maintenance.md
10. 10-scenarios-acceptation-personnalisation.md
11. 11-grille-notation-complementaire.md
12. 12-lacunes-risques-et-dependances.md
13. 13-architecture-cible-recommandee.md
14. 14-plan-de-validation-progressif.md
15. 15-decision-cto-et-verdict.md

Fichiers locaux préexistants non suivis préservés sans modification intentionnelle : deliverables/edunova-phase-2g-c1.2-a-r4.2.1/, deliverables/edunova-phase-2g-c1.2-a-r4.2.4/, deliverables/edunova-phase-2g-c1.2-a-r4/, docs/audits/implementation/phase-2g-c-audit-produit-ux.md, phase-2g-c-backlog-anomalies.md, phase-2g-c-matrice-modules.md, phase-2g-c-matrice-profils.md, phase-2g-c-simulations-metier.md, phase-2g-c1-1-architecture-cible.md et phase-2g-c1-diagnostic-offline-attendance.md. Aucun n'a été ajouté à l'index, supprimé ou écrasé.

## Méthode, fichiers examinés et limites

Inspection statique ciblée des fichiers cités dans 01–09; inventaire des pages/API/migrations/tests existants. Tests seulement lus par nom/contenu ciblé, non exécutés. Pas d'application, navigateur, base, migration ou environnement live. Les statuts de capacités non exécutées restent PARTIAL, DOCUMENTED ou NOT_TESTED; aucune certification de production.

Confirmations : aucun code modifié; aucune base modifiée; aucune migration exécutée; aucun test exécuté; aucun service arrêté/redémarré; aucun commit/push; aucun fichier préexistant non suivi supprimé ou écrasé. Aucun début d'implémentation; attente d'une autorisation CTO distincte.
