# EduNova — Programme directeur de développement

- Date de référence : 14 décembre 2026
- Dépôt de travail : E:\EduNova-dev
- Branche : dev/edunova-completion-2026-12-14
- Base technique : commit f4cd84b
- Gouvernance : exécution par jalons, intégration continue et preuve de fonctionnement.

## 1. Mission

Amener EduNova à un produit ERP scolaire SaaS réellement exploitable par des établissements de RDC, avec une architecture modulaire, une sécurité multi-tenant vérifiable, une expérience utilisateur cohérente et une exploitation reproductible.

Le registre des 50 décisions architecturales validées le 4 décembre 2026 est le référentiel. Ces décisions décrivent la cible et ne constituent pas une preuve d'implémentation. Chaque capacité sera évaluée sur son parcours réel : interface → API → règles métier → persistance → audit → tests.

## 2. Contraintes invariantes

1. Ne jamais développer directement sur main.
2. Ne pas écraser les modifications présentes dans E:\EduNova-projet. Le développement autonome est isolé dans un worktree et une branche dédiés.
3. Ne jamais supprimer, réinitialiser ou migrer les bases locales persistantes sans sauvegarde contrôlée et procédure explicite.
4. Toute donnée scolaire ou financière est tenant-scoped. Les vérifications d'autorisation utilisent le membership actif du tenant, pas seulement le rôle global de l'utilisateur.
5. Les opérations financières sont traçables et corrigées par contre-écriture ; pas de suppression ou réécriture d'un paiement validé.
6. Les devises USD et CDF restent distinctes ; aucune conversion implicite.
7. Les migrations sont versionnées, non destructives et testées sur des bases temporaires.
8. Les traitements IA ne prennent pas de décisions scolaires, disciplinaires ou financières à fort impact sans validation humaine.
9. Pas de microservices prématurés : renforcer d'abord le monolithe modulaire.
10. Toute fonctionnalité déclarée prête doit avoir des critères d'acceptation, tests, contrôle RBAC/ABAC, isolation tenant, erreurs/reprise et documentation.

## 3. Ordre de livraison

### Jalon 0 — Sécurisation du socle
- Corriger les scripts de démarrage et de vérification.
- Éliminer les chemins de disque codés en dur, secrets et comptes de démonstration par défaut.
- Aligner les rôles globaux et les rôles de membership.
- Vérifier les flux d'authentification, sessions, invitations, RBAC/ABAC et isolation multi-tenant.
- Stabiliser la suite de tests, le typage, le lint et les dépendances.

Critères de sortie : tests backend/frontend verts, scanners propres, démarrage local reproductible, aucune exposition réseau par défaut, aucune fuite inter-tenant démontrée.

### Jalon 1 — Parcours scolaires fondamentaux
- Années scolaires, périodes, cycles, classes et matières configurables.
- Dossier élève longitudinal, inscription, réinscription, transfert interne/externe, retrait et diplomation.
- Affectations enseignants/classes/matières.
- Présences quotidiennes, corrections auditées et vues parent/élève.
- Notes, coefficients, barèmes, calculs et validation.
- Délibérations idempotentes et concurrentes, bulletins immuables/versionnés, publication et corrections contrôlées.

Critères de sortie : parcours complet direction → enseignant → parent/élève, tests de règles métier et de concurrence, historique et audit vérifiables.

### Jalon 2 — Gestion financière
- Catalogue de frais versionné et règles d'applicabilité.
- Affectations par élève/classe/année et snapshots.
- Factures, échéanciers, paiements partiels, soldes USD/CDF, reçus.
- Corrections, remboursements et contre-écritures.
- Impayés, rapprochement et clôture de caisse.
- Matrice stricte ADMIN/DIRECTION/ACCOUNTANT/CASHIER et rapports.

Critères de sortie : aucun paiement perdu ou dupliqué, idempotence, rapprochement vérifiable, isolation tenant, audit complet.

### Jalon 3 — Communication et collaboration
- Annonces ciblées selon le rôle actif dans le tenant.
- Centre de notifications, préférences, files de livraison et statuts.
- Adaptateurs email/SMS/push derrière des ports.
- Messagerie contextuelle et journalisation.
- Relances automatiques configurables et désactivables.

Critères de sortie : destinataires calculés côté serveur, retries contrôlés, échecs visibles, consentement/préférences respectés.

### Jalon 4 — SaaS et administration
- Provisionnement d'établissement, profils, campus et multi-sites.
- Membres, invitations, révocation et administration des rôles.
- Plans, abonnements, quotas, suspension/réactivation et facturation SaaS.
- Paramétrage régional, devises, langues, calendriers et politiques scolaires.
- Exports, imports, sauvegardes et restauration testée.

Critères de sortie : cycle de vie d'un établissement et d'un abonnement administrable, données isolées, reprise testée.

### Jalon 5 — UX et portails
- Design system cohérent, navigation par rôle, responsive et accessibilité.
- Parcours direction, enseignant, comptable/caissier, parent et élève.
- Recherche, filtres, pagination, formulaires robustes, états vides/erreurs.
- Actions groupées, import/export guidés, tableaux de bord utiles.
- Retrait des emojis utilisés comme substituts d'icônes et uniformisation des composants.

Critères de sortie : parcours métier sans impasse, navigation clavier, rendu mobile et desktop, tests UI et E2E.

### Jalon 6 — Intégrations, mobile et offline
- API publique versionnée, webhooks signés et idempotents.
- Email/SMS/push, Mobile Money via adaptateurs et environnement sandbox.
- Application Flutter élève/parent selon le périmètre confirmé.
- Cache offline maîtrisé, file locale, synchronisation différée et résolution explicite des conflits.
- Serveur comme source de vérité ; les écritures offline sensibles passent par des règles de conflit et validation.

Critères de sortie : contrats d'intégration documentés, tests de rejeu et de signature, synchronisation testée en réseau dégradé.

### Jalon 7 — IA pédagogique gouvernée
- Assistant enseignant et administratif limité aux permissions du demandeur.
- Synthèses explicables et sourcées, détection de tendances et anomalies.
- Journal des requêtes sensibles, minimisation des données et contrôle humain.
- Aucun diagnostic, classement, sanction, promotion ou décision financière autonome.

Critères de sortie : tests d'isolation et d'injection, traçabilité, explicabilité, validation humaine.

### Jalon 8 — Production et exploitation
- PostgreSQL comme cible de production après étude et migration testée.
- CI/CD avec environnements séparés et secrets gérés.
- Observabilité, métriques, logs structurés, alertes et corrélation.
- Sauvegarde/restauration, PRA, rétention, rotation des secrets.
- Tests de charge, capacité, sécurité applicative et revue de conformité.
- Guide d'exploitation, procédures incident et release.

Critères de sortie : déploiement reproductible, restauration démontrée, seuils de performance définis par mesures, runbooks opérationnels.

## 4. Politique d'exécution

- Une branche de travail dédiée par tranche cohérente ; aucun commit direct sur main.
- Commits petits et explicites, liés à un jalon et à des tests.
- Pas de push, publication, déploiement, création de compte externe, paiement, achat ou envoi réel de communication sans autorisation explicite.
- Les adaptateurs externes sont d'abord testés avec mocks/sandbox.
- Les secrets ne sont jamais écrits dans le dépôt ni dans les journaux.
- Les bases de test sont temporaires ou en mémoire ; toute migration est testée sur une copie jetable.
- Tout blocage ou hypothèse métier non résolue est inscrit dans le registre des décisions ouvertes.

## 5. État initial du chantier

- [x] Worktree autonome créé dans E:\EduNova-dev.
- [x] Branche dev/edunova-completion-2026-12-14 créée depuis f4cd84b.
- [x] Modifications préexistantes de E:\EduNova-projet laissées intactes.
- [x] Correctif du filtrage des annonces fondé sur le membership actif ajouté.
- [x] Tests HTTP du correctif : 9 réussis.
- [x] MyPy ciblé : 0 erreur sur 12 fichiers.
- [x] Scripts PowerShell de démarrage réécrits avec chemins relatifs, écoute loopback par défaut, secret JWT éphémère et seed désactivé par défaut.
- [x] Parseur PowerShell : 5 scripts analysés sans erreur.
- [x] Test de garde réseau : l'écoute 0.0.0.0 est refusée par défaut et ne crée aucune base.
- [x] Suite backend complète sur le worktree autonome : 1 614 tests réussis, 2 avertissements de dépréciation, 203,74 s.
- [x] Frontend après mise à jour des dépendances : 221 tests réussis (47 fichiers), TypeScript sans erreur, build Vite réussi, lint à 0 avertissement et 0 erreur.
- [x] npm audit : 0 vulnérabilité après mise à jour du lockfile (React Router 7.18.7, Vite 8.4.2, Undici 8.14.1, Rolldown 1.4.0, PostCSS 8.5.35) et réinstallation npm ci propre.
- [x] Vitest configuré avec vmThreads : 221 tests en 10,41 s au lieu du coût élevé de création de 47 environnements jsdom isolés.
- [x] Configuration globale React act(...) et correction de la résolution asynchrone du test de correction des présences ; suite relancée sans avertissements act(...).
- [x] Nettoyage qualité frontend : paramètres inutilisés, expression régulière du service worker, enfants React, effet OAuth Google et abonnement React Hook Form corrigés.
- [x] CI renforcée : permissions minimales contents:read, timeout de job, npm audit bloquant et lint frontend bloquant.
- [x] Découpage lazy des routes authentification, élèves, classes, inscriptions, présences, finances et portails ; dashboard et portail élève également chargés à la demande.
- [x] Bundle principal réduit de 961 Ko à 334,10 Ko minifiés (279 Ko à 105,53 Ko gzip) ; avertissement Vite de chunk principal éliminé.
- [ ] Optimiser ultérieurement les chunks StudentDetailPage (380,61 Ko minifiés / 108,88 Ko gzip) et ClassesPage (126,86 Ko / 38,44 Ko) si la mesure réelle de performance le justifie.
- [x] Démarrage backend réel sur base SQLite temporaire : /health HTTP 200, OpenAPI HTTP 200, Cache-Control no-store et X-Content-Type-Options nosniff.
- [x] Démarrage coordonné start.ps1 : API HTTP 200 et frontend HTTP 200 sur ports temporaires configurés ; base temporaire supprimée.
- [x] Démarrage frontend autonome sur port configurable : HTTP 200 ; processus arrêté.
- [x] Scripts PowerShell : 6 fichiers analysés sans erreur ; script Bash validé avec bash -n ; garde réseau négative vérifiée.
- [x] Scripts Windows historiques et contrôle engineering corrigés ; intégration CI reste à auditer.
- [ ] Auditer les autres chemins d'intégration CI et les scénarios de déploiement.
- [ ] Reprendre les parcours fonctionnels par ordre de priorité et mettre à jour ce registre après chaque jalon.

## 6. Définition de terminé

Une tâche est terminée seulement si :
- son comportement est vérifié par un test reproductible ;
- ses règles et cas limites sont documentés ;
- les permissions et l'isolation tenant sont couvertes ;
- les erreurs et reprises sont traitées ;
- le code passe les contrôles pertinents ;
- la documentation et le registre de changements sont à jour ;
- aucun changement non lié ni donnée persistante n'a été altéré.


## 7. Phase 4 — Emploi du temps (première tranche)

- [x] Migration additive 056 : séances et journal d'événements append-only.
- [x] Contrats domaine/application et adaptateur SQLite tenant-scoped.
- [x] Création de séances en brouillon et publication explicite.
- [x] Détection atomique des conflits de classe, groupe/option, enseignant et salle.
- [x] Vérification de l'année scolaire, de l'affectation active et de la matière autorisée.
- [x] API de gestion ADMIN/DIRECTION et lecture personnelle PROF/TEACHER (sans brouillons), filtres et pagination bornée.
- [x] Endpoint de consultation des groupes/options actifs par classe.
- [x] Interface responsive `/app/timetable`, formulaire, filtres de période et publication.
- [x] Navigation et permissions par rôle mises à jour.
- [x] Tests d'intégration backend : 8 réussis.
- [x] Mypy ciblé : 0 erreur sur 20 fichiers ; Ruff ciblé réussi.
- [x] Frontend lint : 0 avertissement/erreur ; TypeScript réussi ; 223 tests/48 fichiers réussis.
- [ ] Suite backend complète non certifiée dans cette tranche : une exécution de diagnostic a dépassé le budget de temps disponible et a été interrompue volontairement après plusieurs dizaines de tests réussis, sans échec observé. Relancer la suite complète dans une fenêtre dédiée.
- [ ] Ajouter tests de concurrence sur base SQLite fichier et tests d'isolation inter-tenant dédiés.
- [ ] Ajouter édition, déplacement, transitions de séance et motif obligatoire.
- [ ] Ajouter modèles récurrents, vue calendrier hebdomadaire et exports.
- [ ] Ajouter les vues parent/élève après validation des règles d'affectation de classe et des relations parent-enfant.

Rapport détaillé : `docs/audits/phase-4-timetable-implementation.md`.
