# Audit produit complet EduNova — Phase 0

**Date :** 18 décembre 2026  
**Périmètre :** audit statique en lecture seule  
**Workspace :** E:\EduNova-adr-implementation  
**Branche :** codex/adr-002-003-004-implementation  
**HEAD contrôlé :** 23baf6ec8cd4a2b5b513c68a9503ace74ce03665  
**Verdict produit :** **BLOCKED pour une recommandation de mise en production**  
**Verdict Phase 0 :** **PASS WITH CONDITIONS** — rapport livré; aucune suite de tests n’a été lancée.

---

## 1. Synthèse CTO

EduNova contient une base de produit large : authentification multi-tenant, admissions, dossiers et inscriptions, structure scolaire, présence, évaluations, bulletins, délibération et promotion, finance, RH, paie, portails parent/élève, communications et assistance. L’inventaire statique compte 44 fichiers de routes API, 38 composants nommés comme pages, 21 dossiers frontend, 344 fichiers de tests Python et 78 fichiers de tests frontend.

Cette ampleur ne démontre pas que l’établissement peut effectuer les opérations quotidiennes sans aide. Cette phase n’a pas exécuté les tests. Les E2E trouvés couvrent des parcours ciblés; certains tests mutateurs sont ignorés par défaut. Le test de cycle scolaire trouvé précise que l’admission est absente. Il n’y a donc pas de preuve récente du cycle complet admission → réinscription, ni de validation de tous les rôles, écrans, intégrations et moteurs de base.

Trois constats concrets doivent être traités avant une exploitation réelle :

1. Le conteneur applicatif appelle l’initialisation de la base dans son constructeur; le chemin PostgreSQL applique les migrations pendant cette initialisation. Le démarrage devient donc porteur d’un changement de schéma.
2. Flutterwave contient une simulation : création et confirmation renvoient des résultats locaux prédéfinis, et la vérification du webhook renvoie vrai si une clé est présente. Aucun appel de cette passerelle n’a été trouvé dans les routes de paiement examinées. Elle ne doit pas être annoncée comme opérationnelle.
3. La déconnexion efface la file d’appels hors ligne sans synchronisation ni confirmation. Une saisie en attente peut être perdue.

Autres écarts visibles : l’affectation d’un frais de classe ne couvre que les élèves actifs au moment de l’opération; le portail parent expose un résumé financier mais aucune route de reçu PDF parent n’a été trouvée; la route de planning personnel examinée est réservée aux enseignants et aucun planning élève n’a été trouvé.

**Conclusion :** l’architecture et la couverture fonctionnelle sont prometteuses, mais un lancement comme ERP scolaire complet est prématuré. La fiabilité du cycle métier, la sécurité opérationnelle, l’UX réelle, les intégrations et la restauration doivent être démontrées sur des environnements jetables.

---

## 2. Méthode et protection du workspace

### Observations

- Chemin, branche et HEAD contrôlés et conformes aux références.
- Avant le rapport, l’état Git contenait 62 fichiers suivis modifiés, 39 chemins non suivis et aucun changement indexé. Ce travail préexistait à l’audit.
- Un processus PostgreSQL écoute sur les ports 5432 et 5433. Aucun processus n’a été arrêté et aucun serveur n’a été lancé.
- Les noms de bases et de fichiers temporaires ont été inventoriés sans lire leur contenu. Aucune base persistante n’a été ouverte ou modifiée.
- Aucun secret n’a été lu ou reproduit.
- Aucun test, navigateur ou scénario avec écriture n’a été exécuté. Le constructeur du conteneur initialise la base, donc démarrer l’application sans environnement jetable garanti aurait été imprudent.

### Limites

Il s’agit d’une revue statique des sources, des tests présents et des documents. Elle ne mesure pas les clics ou le temps des utilisateurs, ne confirme pas les intégrations en situation réelle et n’établit pas que les tests passent sur ce HEAD. Les conclusions correspondantes sont qualifiées NOT_TESTED.

### Consultations effectuées

Contrôle Git, inventaires par Get-ChildItem et rg --files, recherches ciblées rg -n et lecture de sources/docs par Get-Content. Aucun test, migration, démarrage, commit, push, nettoyage ou restauration.

---

## 3. Inventaire des modules et statuts

**OPERATIONAL** exige un fonctionnement démontré; aucun module n’a reçu ce statut, puisque les tests et parcours n’ont pas été exécutés dans cette phase. **PARTIAL** indique une limite observable. **SIMULATED** désigne un résultat simulé. **NOT_CONFIGURED** désigne une intégration dont la configuration réelle n’est pas établie. **BROKEN** exige un défaut reproduit; aucun défaut n’a été reproduit en exécution ici. **NOT_TESTED** signifie que le code existe mais que son fonctionnement n’a pas été démontré.

| Domaine | Objectif / utilisateurs / dépendances | Statut | Observation et manque principal |
|---|---|---|---|
| Authentification et tenants | Inscription d’établissement, connexion, sélection de tenant, comptes, rôles, invitations, Google, TOTP | NOT_TESTED | Les routes existent; aucun flux n’a été exécuté récemment. |
| Mise en service et structure scolaire | Profil d’école, années, périodes, classes, matières, options, calendriers | NOT_TESTED | Plusieurs réglages interdépendants; simplicité et ordre de configuration non démontrés. |
| Admission | Candidature, pièces, décision et conversion en élève | NOT_TESTED | Code et tests présents dans le workspace; scénario E2E du cycle scolaire indique que l’admission n’est pas couverte. |
| Élèves, responsables et inscriptions | Dossiers, matricule, responsables, documents, import, inscription et affectation | PARTIAL | Fonctions réparties sur plusieurs domaines; relation aux frais futurs incomplète. |
| Cycle académique | Affectations, présence, évaluations, résultats, bulletins, délibération, promotion | NOT_TESTED | Tests et use cases présents; cycle complet non exécuté ici. |
| Emploi du temps | Création, publication et consultation des séances | PARTIAL | La route personnelle vérifiée est réservée aux enseignants; aucun endpoint élève trouvé. |
| Finance élèves | Frais, affectations, paiements partiels, soldes, reçus et rapports | PARTIAL | Ledger et flux manuels présents; affectation de frais de classe ponctuelle, sans couverture automatique des inscriptions ultérieures. |
| Paie | Montant net par période, publication, remise en espèces, correction et PDF | PARTIAL | Routes finance présentes; aucun self-service employé identifié et aucun cycle de paie testé. |
| RH | Personnel, contrats/affectations, congés, invitations | NOT_TESTED | Pages, routes et contrôles présents; confidentialité et droits non testés exhaustivement. |
| Portail professeur | Classes, appel, notes, planning | PARTIAL | Points d’entrée et contrôle d’affectation existent; quotidien mobile et bout en bout non démontrés. |
| Portail parent | Enfants associés, bulletins, présence, périodes, résumé financier | PARTIAL | Association parent-enfant contrôlée; reçu PDF parent non trouvé. |
| Portail élève | Profil, dossier/périodes, présence, solde, ressources | PARTIAL | Fonctions présentes; planning et reçu autonome non trouvés dans les routes vérifiées. |
| Communications | Annonces internes | PARTIAL | Cycle de publication visible; livraison externe et statut de réception non prouvés. |
| Tableaux de bord / IA | Indicateurs, copilote, intelligence financière | NOT_TESTED | Routes et composants existent; données, permissions, qualité et disponibilité non validées. |
| Modules personnalisés / contrôle plateforme | Extension et administration de plateforme | NOT_TESTED | UI et API présentes; isolation tenant et interconnexions métier non démontrées. |

La navigation frontend utilise des routes chargées à la demande, RequireRole, des éléments filtrés par rôle, une recherche de modules et un lien de saut au contenu. Cela constitue une base, pas une preuve que les contrôles backend sont complets.

---

## 4. Portails et profils métier

| Profil | Capacités repérées | Besoin quotidien | État constaté |
|---|---|---|---|
| Administrateur | Paramétrage, membres/rôles, structure scolaire, outils admin | Préparer une école sans comprendre les termes techniques | PARTIAL : beaucoup de surface; onboarding guidé et matrice de droits non exécutés. |
| Direction | Tableaux de bord, décisions académiques, consultations et configuration | Comprendre rapidement situation académique/financière | NOT_TESTED : données et droits non validés sur tenant rempli. |
| Secrétariat | Admission, dossiers, inscriptions, responsables, documents | Inscrire un élève sans répétition ni navigation superflue | PARTIAL : plusieurs domaines; continuité complète non prouvée. |
| Enseignant | Affectations, classe, présence, notes, planning | Faire appel et saisir les notes rapidement sur mobile | PARTIAL : routes ciblées visibles; aucun parcours réel exécuté. |
| Comptable | Fonctions et rapports financiers selon rôle | Contrôler mouvements, soldes et exports | NOT_TESTED : aucune clôture ou rapprochement démontré. |
| Caissier | Entrée financière, paiements et reçus | Retrouver un élève, encaisser, imprimer et retrouver le reçu | NOT_TESTED : test d’écran et d’encaissement non exécuté. |
| Parent | Enfants liés, bulletin, présence, périodes, résumé de facturation | Trouver rapidement les informations de ses enfants | PARTIAL : reçu dédié non trouvé; activation non exécutée. |
| Élève | Profil, périodes, dossier, présence, solde, ressources | Voir son horaire et ses informations essentielles | PARTIAL : planning élève absent du périmètre API examiné. |

**Matrice de présence des points d’entrée** — ✓ signifie point d’entrée repéré, ? accès/effet non vérifié, — aucun point d’entrée repéré dans le périmètre :

| Fonction | Admin | Direction | Secrétariat | Enseignant | Comptable | Caissier | Parent | Élève |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Configuration école | ✓ | partiel | — | — | — | — | — | — |
| Admission / inscription | ✓ | ? | ✓ | — | — | — | — | — |
| Présence | ✓ | ? | ? | ✓ | — | — | ? lecture | ? lecture |
| Notes / bulletin | ✓ | ✓ | ? | ✓ saisie | — | — | ✓ lecture | ✓ lecture |
| Frais / paiement / reçus | ✓ | ? | — | — | ✓ | ✓ | résumé | résumé |
| Paie | ✓ | ? | — | — | ✓ | ? | — | — |
| Planning personnel | ✓ | ? | — | ✓ enseignant | — | — | — | — |

Ce tableau recense les entrées repérées; il ne valide pas les autorisations. Il faut tester côté serveur chaque rôle pour lecture, création, modification, validation, export et téléchargement.

---

## 5. Anomalies métier, techniques et UX

### Frais et inscription — priorité P1

Dans le repository de facturation, l’affectation à une classe sélectionne les élèves actifs déjà affectés à cette classe et cette année au moment de la demande, puis crée charges et affectations. Aucun déclencheur à l’inscription/affectation tardive n’a été trouvé dans le parcours vérifié. Un nouvel élève peut manquer un frais attendu. Il faut décider si l’école relance manuellement ou si EduNova attribue les frais publiés à l’arrivée, avec idempotence et règles pour transfert, exonération et sortie.

### Portails parent et élève — priorité P1

Le portail parent propose un résumé financier, mais aucune route de reçu PDF parent n’a été trouvée. La route PDF parent visible concerne les bulletins. L’accès au reçu dans le portail élève n’a pas non plus été trouvé dans les routes examinées. À vérifier avec le flux frontend et à spécifier si ces portails doivent donner accès aux reçus.

### Planning élève — priorité P1

La route /timetable/sessions/mine vérifiée est protégée pour enseignant; la liste générale est réservée à l’administration/direction. Aucun équivalent élève n’a été repéré. Si l’élève doit utiliser le portail chaque jour, l’horaire doit être étudié.

### Présence hors ligne — priorité P0

À la déconnexion, le service frontend efface la session puis appelle clearAllOfflineAttendance sans synchronisation préalable ni confirmation visible dans ce flux. Les erreurs de nettoyage sont ignorées. Des appels en attente pourraient être perdus. Il faut prévenir la perte avant d’ajouter des fonctionnalités offline.

### Paiements externes — P0 avant activation

L’adaptateur Flutterwave simule création et confirmation de paiement; la vérification de signature de webhook renvoie vrai si la clé est renseignée. Aucun appel de cet adaptateur n’a été trouvé dans les routes métier de paiement. Ne pas activer ni annoncer le connecteur tant que l’implémentation réelle, la vérification cryptographique, l’idempotence et le rapprochement ne sont pas validés.

### Migrations au démarrage — P0 de gouvernance

ApplicationContainer appelle database.initialize() dans son constructeur. PostgreSQL applique les migrations depuis initialize(). Cela rend le démarrage porteur d’une évolution de schéma, alors que la documentation d’architecture décrit des migrations contrôlées et testées. La politique doit être réconciliée avant production, puis vérifiée sur une base temporaire.

### UX/UI et accessibilité

**Bonnes bases observées :** menu filtré par rôle, recherche, routes protégées, chargement à la demande, lien de saut clavier, éléments aria/live et test responsive d’écran de connexion à 360/390/768/1366 px.

**Limites :** le test responsive repéré ne couvre que le login. Pas de mesure de clics/temps sur caisse, inscription, appel, notes ou parent. Les 38 pages et leurs états vide/erreur/refus/session expirée/conflit ne sont pas validés en E2E. Aucun audit complet lecteur d’écran ou automatisation d’accessibilité n’a été repéré dans ce passage. L’application n’a pas été démarrée pour inspection visuelle car son démarrage initialise la base.

États à tester en priorité : liste vide, inscription doublon, classe pleine, frais déjà attribué, réseau coupé durant paiement/appel, API ressource indisponible, session expirée, refus de permission, export échoué et annulation d’action sensible.

---

## 6. Sécurité et isolation

### Contrôles visibles

Authentification et tenant sont déterminés côté serveur; des gardes de rôles existent au backend. Le code utilise des tokens, refresh, TOTP et Argon2. Des paramètres de production contrôlent certains prérequis comme secret JWT, CORS et URL PostgreSQL. Des en-têtes de sécurité et une liste d’origines CORS sont définis. Les associations parent-élève et invitations sont explicites.

### Risques / preuves manquantes

- Le rate limiter du conteneur est InMemoryRateLimiter : ses compteurs ne sont pas partagés entre workers.
- La configuration d’adresse IP cliente derrière proxy doit être vérifiée; une mauvaise configuration peut partager la limite entre utilisateurs.
- Une CSP est ajoutée à certaines réponses API non-HTML; la protection HTML/SPA doit être vérifiée au déploiement.
- Pas de tests inter-tenant exécutés sur documents, admissions, responsables, bulletins, paie et exports.
- Un contrôle frontend ne prouve pas l’autorisation backend.
- Aucun test d’intrusion, fuzzing, analyse de dépendances, charge ou revue d’exécution n’a été effectué.
- TLS, secrets de production, sauvegardes chiffrées, restauration et exploitation dépendent du déploiement et ne sont pas établis par la seule lecture du dépôt.

Aucune fuite inter-tenant n’a été démontrée; l’isolation n’est pas pour autant déclarée sûre sans essais.

---

## 7. Intégrations et interopérabilité

| Intégration | Statut | Preuve / conclusion |
|---|---|---|
| Flutterwave | SIMULATED | Création/confirmation simulées; signature de webhook non implémentée; non relié aux routes de facturation examinées. |
| Stripe | NOT_TESTED | Adaptateur/configuration présents; aucun consommateur métier repéré dans les recherches. |
| Brevo | PARTIAL / dépend de configuration | Appelé dans un parcours d’inscription d’établissement; clé non lue, envoi réel non vérifié. |
| Courier / Firebase push | NOT_CONFIGURED ou SIMULATED | Adaptateurs présents; Firebase contient des méthodes à succès local et un TODO de push. Livraison non prouvée. |
| Google Classroom / Calendar | NOT_TESTED | Services/configuration visibles; synchronisation réelle non démontrée. |
| Moodle / Jitsi | NOT_TESTED | Adaptateurs présents; aucun parcours connecté ni reprise d’erreur démontré. |
| Annonces EduNova | PARTIAL | Publication interne visible; pas preuve d’envoi externe ou de réception. |
| Ressources académiques | PARTIAL | Source externe visible depuis le portail; disponibilité, quotas, licences et panne non testés ici. |
| Import CSV | NOT_TESTED | Parcours de prévisualisation/import présent; correspondance, erreurs et rapprochement à prouver avec données synthétiques. |

Un adaptateur n’est pas une intégration activée. Le statut final nécessite un tenant de test, une configuration dédiée, des échanges réels et la preuve de reprise d’erreur.

---

## 8. Tests, performance et maintenabilité

**Tests trouvés :** 344 fichiers de tests Python, 78 fichiers de tests frontend, E2E Playwright d’authentification, UX et workflow. Le workflow E2E inscription/paiement est ignoré par défaut et exige EDUNOVA_E2E_ALLOW_MUTATIONS=true et une base jetable. Le scénario d’intégration du cycle scolaire utilise SQLite en mémoire mais sa docstring indique que l’admission n’est pas incluse. Aucun de ces tests n’a été lancé ici.

**Non mesuré :** résultat pytest/Vitest/Playwright/Ruff/mypy/TypeScript/build, migration sur PostgreSQL jetable, charge/latence, sauvegarde/restauration, erreurs fournisseurs, documents volumineux et concurrence utilisateur.

Aucun mécanisme de sauvegarde/restauration de production n’a été identifié dans le périmètre applicatif. Les décisions et backlog exigent un exercice de restauration. Un exercice ponctuel de copie SQLite décrit dans un rapport antérieur n’est pas une procédure de sauvegarde et restauration de production.

Le workspace contient beaucoup de changements déjà présents, dont admissions/migration 092, routes et dépôts, paie/finance, academic, auth, tests et nombreux fichiers frontend/styled-system. Ces éléments doivent être préservés. Les lots suivants doivent limiter les modifications et établir leurs résultats sur des bases temporaires.

---

## 9. Notation pondérée Phase 0

Le score mesure la préparation démontrée dans cette phase, pas le potentiel du produit.

| Domaine | Poids | Note | Motif |
|---|---:|---:|---|
| Fonctionnalités métier | 20 | 52/100 | Couverture large; cycle complet non exécuté et frais tardifs non auto-attribués. |
| Simplicité des portails | 15 | 45/100 | Recherche/filtrage par rôle présents; parcours multi-domaines et étapes non mesurés. |
| UX/UI et accessibilité | 15 | 52/100 | Bonnes fondations; responsive métier et audit accessibilité non démontrés. |
| Sécurité et isolation | 15 | 62/100 | Auth et contrôles backend présents; matrice complète non testée, rate limiter en mémoire. |
| Fiabilité des données | 10 | 60/100 | Transactions/tests présents; migrations au démarrage, pas de campagne métier exécutée. |
| Tests et parcours | 10 | 54/100 | Volume de tests utile; E2E mutateurs ignorés par défaut, admission absente du cycle, rien exécuté. |
| Performance / mobile | 5 | 55/100 | Pagination et smoke login responsive; pas de mesures de charge ni de parcours mobile métier. |
| Architecture / maintenabilité | 5 | 65/100 | Domaines séparés et adaptateurs; responsabilités de migration et grand diff à gérer. |
| Intégrations / interopérabilité | 5 | 30/100 | Adaptateurs nombreux, plusieurs non raccordés ou simulés. |
| **Total pondéré** | **100** | **53/100** | **Insuffisant pour recommander la production.** |

---

## 10. Classement des corrections

### P0 — Bloqueurs

1. Séparer démarrage applicatif et migrations contrôlées; définir sauvegarde, validation et comportement d’échec.
2. Laisser les paiements externes désactivés jusqu’à preuve de flux complet avec webhook signé.
3. Préserver/synchroniser la file d’appel hors ligne avant déconnexion ou changement de tenant.
4. Définir et tester backup/restauration sur environnement isolé; fixer RPO/RTO.
5. Tester la matrice backend des rôles et les accès horizontaux inter-tenant.

### P1 — Parcours et données métier

6. Prouver admission → pièces → décision → conversion → inscription → affectation, y compris doublon, failpoint et droits.
7. Décider comment les frais s’appliquent aux élèves ajoutés après publication/affectation.
8. Clarifier l’accès aux reçus pour parent et élève.
9. Décider et réaliser l’accès au planning élève si attendu.
10. Valider paiements partiels, solde, exonération, transfert, corrections, devises, exports et rapprochement.
11. Valider les profils comptable et caissier séparément, y compris clôture.

### P2 — Qualité produit / exploitation

12. Observer les tâches quotidiennes par rôle et mesurer étapes, re-saisie et erreurs.
13. Tester UX mobile, clavier et lecteur d’écran pour caisse, présence, notes et portails.
14. Qualifier chaque connecteur et sa panne/reprise.
15. Définir observabilité, quotas, performance par tenant et exploitation.
16. Vérifier import CSV, champs non reconnus, rapprochement et reprise.

---

## 11. Plan d’exécution par lots

| Lot | Travail | Porte de validation |
|---|---|---|
| A — Protection et audit | **Livré par ce rapport.** | État Git protégé, inventaire, risques et plan documentés. |
| B — Admissions / Phase 2G-B | Tests isolés V01–V16, permissions, transactions, idempotence, documents, SQLite et PostgreSQL jetable. | Rapport de preuve et anomalies; pas de DB existante touchée. |
| C — UX et accès | Parcours par rôle, login, navigation, formulaire, responsive, états et accessibilité. | Parcours mesurés et propositions avant changements. |
| D — Cycle scolaire | Admission, inscription, pédagogie, délibération, promotion, redoublement, transfert, sortie. | Assertions E2E sur relations, effets secondaires, audit et tenant. |
| E — Finance | Frais, nouveaux entrants, versements, reçus, exemptions, corrections, clôture/export. | Totaux rapprochés, idempotence et reçus prouvés. |
| F — RH / administration | Membres, permissions, personnel, congés, paie nette par période et corrections. | Matrice de rôles et parcours RH/paie vérifiés. |
| G — Communications / interopérabilité | Notifications, passerelles, imports/exports, synchronisations. | Statut réel/simulé/non configuré établi par connecteur. |
| H — Validation finale | E2E, sécurité, performance, accessibilité, restauration, tests utilisateur. | Score révisé et décision CTO finale. |

Les lots B à H ne sont pas autorisés par ce rapport. Attendre l’instruction après revue de la Phase 0.

---

## 12. Références ciblées

- Initialisation dans le constructeur : src/presentation/api/container.py:280-294.
- Migrations PostgreSQL : src/infrastructure/persistence/postgresql_database.py:383-435.
- Affectation de frais classe : src/billing/infrastructure/sqlite_repository.py:310-410; route src/presentation/api/routes/billing.py:332-345.
- Planning enseignant : src/presentation/api/routes/timetable.py:122-160.
- Portail parent : src/presentation/api/routes/parent_portal.py:139-295.
- Portail élève : src/presentation/api/routes/student_portal.py:96-253.
- Déconnexion et suppression file : frontend/src/features/auth/services/auth.service.ts:169-189; frontend/src/features/attendance/offline-attendance-queue.ts.
- Flutterwave simulé : src/integrations/infrastructure/services/flutterwave_payment_gateway.py:65-114 et :190-214.
- Configuration des adaptateurs : src/presentation/api/container.py:1024-1132.
- Cycle E2E et admission absente : tests/integration/test_school_cycle_e2e_isolated.py:18-32.
- E2E mutateur ignoré par défaut : frontend/tests/e2e/workflows.spec.ts:1-10.
- Smoke UX login responsive : frontend/tests/e2e/ux-smoke.spec.ts:1-30.
- Rate limiter : src/presentation/api/container.py:719-724.
- En-têtes/CORS : src/presentation/api/app.py:331-359.
- Exigence de restauration/migrations contrôlées : docs/architecture/DECISIONS_ARCHITECTURALES_50.md, section 3.6.

---

## Décision de Phase 0

**PASS WITH CONDITIONS.** Le livrable de lecture seule est produit. Aucun test d’exécution ni scénario destructif n’a été lancé; les limites sont déclarées.

**Décision CTO sur l’état du produit : BLOCKED pour production.** Motifs principaux : preuve E2E incomplète, migrations au démarrage, paiements externes simulés, perte potentielle de présence hors ligne et restauration non démontrée.

**Point d’arrêt :** attendre la validation de l’utilisateur avant de commencer le lot B ou d’appliquer une correction.

$j