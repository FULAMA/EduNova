# Phase 0 — Inventaire technique EduNova

- Date : 2026-12-14
- Dépôt : `E:\\EduNova-projet` — `FULAMA/EduNova`
- Branche d'audit : `audit/edunova-2026-12-14` (créée depuis `fix/security-rbac-integrity-phase-3`)
- Commit de base : `f4cd84b`
- Méthode : inspection locale du dépôt et lecture de code. Les niveaux sont conservateurs ; une présence de code ou de tests ne prouve pas à elle seule le parcours complet en production.

## 1. Hypothèses de cadrage

- [LU] Marché prioritaire déduit des artefacts et devises : RDC, avec USD et CDF. Preuves : `src/billing/domain/money.py`, `.env.example`, `docs/product/EDUNOVA_COMPETITIVE_AND_FUNCTIONAL_ANALYSIS_RDC_2026-12.md`.
- [LU] Cible principale : établissements scolaires primaire et secondaire ; l'architecture prévoit plusieurs établissements par compte, mais le supérieur, la formation professionnelle et les groupes multi-entités ne sont pas démontrés comme parcours complets.
- [LU] Modèle commercial : SaaS multi-tenant envisagé ; abonnement, facturation plateforme, quotas et provisioning commercial ne sont pas démontrés dans les modules opérationnels lus.
- [LU] Application web React ; un répertoire mobile existe (`mobile/student_app`) mais son état fonctionnel n'a pas encore été audité.

## 2. État réel du dépôt et précautions

- [VÉRIFIÉ] Branche initiale : `fix/security-rbac-integrity-phase-3`, HEAD `f4cd84b`.
- [VÉRIFIÉ] Arbre de travail déjà sale avant l'audit : 29 chemins signalés par Git. Modifications suivies sous `frontend/styled-system/**` et fichiers non suivis `ci_watch_35.log`, `pip_audit_phase_b.log`, `pytest_phase_b.log`. Ces changements préexistants ont été conservés ; aucun nettoyage/stash n'a été exécuté.
- [VÉRIFIÉ] Nouvelle branche `audit/edunova-2026-12-14` créée sans réinitialiser ni écraser les modifications présentes.
- [VÉRIFIÉ] Les bases locales présentes incluent `edunova.db`, `edunova_runtime.db`, `edunova_test.db` et `.edunova/audit.sqlite3`. Elles sont exclues de toute manipulation durant cet audit.
- [VÉRIFIÉ] E: dispose d'environ 400 Go libres. Le volume système C: dispose d'environ 1,5 Go libres au moment de l'inspection ; éviter les installations et builds lourds sur C:.

## 3. Sources effectivement lues

- [LU] `README.md`, `pyproject.toml`, `frontend/package.json`, `.env.example`, `frontend/.env.example`, `pytest.ini`.
- [LU] `.github/workflows/edunova-ci.yml`.
- [LU] `src/presentation/api/app.py`, `src/presentation/api/container.py`, `src/presentation/api/dependencies/auth.py`.
- [LU] Routes : `students.py`, `enrollments.py`, `billing.py`, `report_cards.py`, `communications.py`, `parent_portal.py`, `student_portal.py`, `attendance.py`, `academic_records.py`.
- [LU] Services/règles : `src/billing/application/service.py`, `src/billing/domain/money.py`, `src/communications/application/use_cases/create_announcement.py`, `src/academic/application/use_cases/student_import.py`, `src/academic/application/use_cases/apply_student_promotion.py`.
- [LU] Documentation existante : `docs/audit/EDUNOVA_SECURITY_AUDIT.md`, `EDUNOVA_DATABASE_AUDIT.md`, `EDUNOVA_TECHNICAL_AUDIT.md`.
- [VÉRIFIÉ] Arborescence des contextes backend, des features frontend et des suites d'intégration/presentation inspectée par listing local.
- [LU] Le README annonce 55 migrations ordonnées ; le listing local de `src/infrastructure/persistence/migrations/versions` confirme 55 fichiers `migration_*.py`.

## 4. Stack et architecture

| Élément | Constat | Preuve |
|---|---|---|
| Backend | [LU] Python 3.13, FastAPI 0.163.2, Pydantic 2, Uvicorn | `pyproject.toml` |
| Persistance | [LU] SQLite, migrations versionnées, dépôts SQL | `README.md`, `src/infrastructure/persistence/**` |
| Sécurité | [LU] JWT, Argon2, TOTP, Google Identity, rôles par membership | `src/presentation/api/dependencies/auth.py`, `src/identity/**` |
| Frontend | [LU] React 19, TypeScript 6, Vite 8, Panda CSS, Vitest 5 | `frontend/package.json` |
| Tests UI | [LU] Vitest, Testing Library implicite dans suites ; Playwright présent comme dépendance mais usage e2e non établi | `frontend/package.json`, `frontend/src/features/**` |
| CI | [LU] GitHub Actions sur Windows : compile, mypy, Ruff, Bandit, pip-audit, pytest, tsc, Vitest, build | `.github/workflows/edunova-ci.yml` |
| Déploiement | [HYPOTHÈSE] Aucun pipeline de déploiement, stratégie d'hébergement, provisionnement ou observabilité opérationnelle démontré par les fichiers lus | CI limitée à vérification |
| API | [LU] FastAPI expose /health ; docs OpenAPI désactivées en production | `src/presentation/api/app.py` |

L'architecture backend est organisée par contextes : `identity`, `tenancy`, `academic`, `billing`, `communications`, `school`, `integrations`, `shared`, `infrastructure`, `presentation`. Les use cases et interfaces sont séparés dans plusieurs contextes, mais cette séparation ne constitue pas une preuve d'exhaustivité métier.

## 5. Modules présents et maturité provisoire

Échelle stricte 0–4 définie dans le mandat. Les niveaux 1–2 ci-dessous sont des évaluations de code lu, pas des tests d'acceptation client.

| Module | Niveau | État et preuve |
|---|---:|---|
| Authentification / sessions | 2 | [LU] Login, refresh, logout, TOTP, Google Identity présents ; parcours et sécurité complète à rejouer. Routes auth + `src/identity/application/use_cases/**`. |
| Tenancy / memberships | 2 | [LU] Tenant, memberships, sélection de tenant, provisionnement initial présents ; administration SaaS commerciale non démontrée. `src/tenancy/**`. |
| Dossiers élèves | 2 | [LU] CRUD, doublons potentiels, lifecycle, import preview/commit. Import limité aux noms, email, téléphone, matricule ; pas de date de naissance dans le payload lu. `students.py`, `student_import.py`. |
| Inscriptions / transferts | 2 | [LU] Enroll, transfer, withdraw, graduate ; couverture des transitions et effets financiers à vérifier. `routes/enrollments.py`. |
| Structure académique | 2 | [LU] Années, calendriers, périodes, classes, matières, options, affectations. Aucun emploi du temps visible dans les routeurs listés. |
| Notes / dossiers académiques | 2 | [LU] Saisie, correction, validation, contestations, calculs et risque présents ; règles nationales, barèmes configurables et calculs massifs à vérifier. |
| Délibérations / bulletins | 2 | [LU] Préparation, validation, publication, correction, PDF ; traitement 500 élèves et audit des snapshots non exécutés. |
| Présences | 2 | [LU] Saisie de classe, correction, statistiques, consultation parent/élève ; alertes automatiques non démontrées. |
| Finances scolaires | 2 | [LU] Charges, catalogue versionné, affectations par classe, paiements idempotents, contre-écritures, soldes USD/CDF, reçus, impayés et relances enregistrées. Comptabilité générale et clôture caisse non démontrées. |
| Communications | 1 | [LU] Annonces DRAFT/PUBLISHED/ARCHIVED ; livraison SMS/e-mail/push et automatisation d'absence non démontrées dans le use case lu. |
| Portail parent | 2 | [LU] Contrôle parent-enfant avant notes, PDF, présences et solde financier ; UX multi-enfants et parcours 3 enfants non exécutés. |
| Portail élève | 2 | [LU] Profil, périodes, dossier académique, présences ; emploi du temps non démontré. |
| Portail enseignant | 1 | [LU] Affectations et page frontend présente ; saisie enseignant de bout en bout et filtrage par classe à tester. |
| Audit métier | 2 | [LU] Routeur audit et événements de cycle de vie présents ; intégrité, recherche, export et immutabilité à éprouver. |
| Intégrations | 1 | [LU] Adaptateurs/contrats pour plusieurs fournisseurs ; connectivité réelle, secrets, webhooks et statut opérationnel non vérifiés. |
| Plateforme SaaS (plans, quotas, billing) | 0 | [LU] Pas de contexte de plateforme opérationnel complet ; documentation antérieure mentionne une préparation, pas un produit d'abonnement démontré. |
| RH / paie / contrats | 0 | [LU] Aucun module opérationnel correspondant observé dans l'arborescence backend. |
| Bibliothèque / transport / cantine / internat / infirmerie | 0 | [LU] Aucun module opérationnel identifié dans les contextes listés. |
| Mobile / offline-first | 1 | [LU] Dossier `mobile/student_app` et document de conception offline ; exécution et synchronisation non vérifiées. |

## 6. Rôles et permissions visibles

- [LU] Rôles financiers déclarés : `ADMIN`, `DIRECTION`, `ACCOUNTANT`, `CASHIER`. Saisie financière réservée à `ADMIN`, `DIRECTION`, `ACCOUNTANT` dans `auth.py`.
- [LU] Alias `TEACHER` normalisé vers `PROF` dans `require_role`.
- [LU] `get_tenant_context` valide tenant actif et membership actif ; `require_role` vérifie le rôle du membership courant.
- [LU] Plusieurs routes parent vérifient explicitement le lien parent-enfant avant exposition des données.
- [HYPOTHÈSE] La granularité permission par action/ressource et l'administration des rôles ne sont pas encore évaluées exhaustivement.

## 7. Tests, CI et exécution

- [VÉRIFIÉ] 283 fichiers de tests Python `test_*.py` repérés sous `tests` (compte fichier, pas nombre de tests).
- [VÉRIFIÉ] 126 fichiers TypeScript/TSX repérés sous `frontend/src`.
- [LU] Tests d'intégration dédiés : billing, RBAC, communications, import élèves, portails, bulletins, MFA, isolation et concurrence des délibérations.
- [LU] CI exécute la chaîne backend et frontend ; le workflow lu ne montre pas de déploiement.
- [VÉRIFIÉ] La suite pytest locale a été lancée dans un répertoire temporaire sous %TEMP%, sans cibler les bases locales du projet ; résultat détaillé à consigner après terminaison.
- [HYPOTHÈSE] Couverture de code réelle inconnue à ce stade ; la présence de `pytest-cov` ne suffit pas à démontrer un seuil ou une couverture pertinente.

## 8. Constats initiaux

- **F-001 — S1 — Plateforme SaaS incomplète** : tenant/membership existe, mais plans, abonnement, suspension commerciale, quotas, sauvegarde/restauration et support ne sont pas démontrés comme parcours administrables. Preuves : `src/tenancy/**`, absence de routes platform dédiées dans la liste des routeurs de `app.py`.
- **F-002 — S1 — Communication non prouvée en livraison** : annonces stockées et publiables, mais envoi SMS/e-mail/push non relié dans le use case de création. Preuve : `src/communications/application/use_cases/create_announcement.py`.
- **F-003 — S1 — Couverture métier RH et services scolaires absente** : aucun code de module RH/paie, transport, cantine, bibliothèque, internat ou infirmerie observé dans `src/`.
- **F-004 — S1 — Absence de gestion d'emploi du temps observée** : aucun routeur/use case timetable dans les routeurs listés et les modules métier inspectés.
- **F-005 — S1 — Import élèves incomplet pour une migration réelle** : import preview/commit ne transporte que first_name, last_name, email, phone, registration_number ; dates de naissance, responsables, classe, pièces et colonnes requises dynamiques absents du flux lu. Preuves : `student_import.py`, `routes/students.py`.
- **F-006 — S1 — Rate limiting non distribué** : documentation de sécurité existante identifie `InMemoryRateLimiter` ; un processus/multi-instance ne partage pas l'état. À confirmer dans le wiring de production. Preuve : `src/identity/infrastructure/security/in_memory_rate_limiter.py`, `container.py`.
- **F-007 — S1 — Déploiement et exploitation SaaS non démontrés** : CI de validation uniquement ; aucun workflow de déploiement, backup/restore ou observabilité n'a été établi dans les fichiers lus. Preuve : `.github/workflows/edunova-ci.yml`.
- **F-008 — S2 — Risque de modification de fichiers générés frontend** : les fichiers `frontend/styled-system/**` étaient déjà modifiés avant l'audit ; l'origine et le caractère reproductible des modifications restent à établir. Preuve : `git status` initial.
- **F-009 — S2 — Dépendances et environnements divergents à revalider** : audit de sécurité historique signale un écart entre versions déclarées et environnement virtuel ; il n'est pas considéré comme actuel sans réexécution. Preuve : `docs/audit/EDUNOVA_SECURITY_AUDIT.md`, section dépendances.
- **F-010 — S2 — Limite de stockage SQLite / architecture mono-fichier** : SQLite peut convenir à un pilote à faible concurrence, mais l'architecture de production multi-écoles exige mesure de contention, stratégie de sauvegarde et plan de migration. Preuve : `pyproject.toml`, `src/infrastructure/persistence/database.py`.

## 9. Limites de cette phase

- Aucun changement de code produit, de configuration ou de base locale.
- Pas encore de test navigateur ni de parcours client complet.
- Les résultats des tests lancés localement seront distingués des rapports historiques.
- Les scores métier sont provisoires et seront affinés dans les phases 1 à 5.
