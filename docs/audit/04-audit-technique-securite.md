# Phase 4 — Audit technique, architecture et sécurité

Date : 2026-12-14. Lecture du dépôt local sur E:, inspection des routes et exécution de contrôles statiques. Aucune modification du code produit ni des bases applicatives.

## 1. Résultats des contrôles réellement exécutés

| Contrôle | Résultat | Détail |
|---|---|---|
| Python compileall | [VÉRIFIÉ] PASS | `.venv/Scripts/python -m compileall -q src tests` |
| MyPy | [VÉRIFIÉ] PASS | 561 fichiers source, 0 erreur |
| Ruff | [VÉRIFIÉ] PASS | `ruff check src tests`, exit code 0 |
| Bandit | [VÉRIFIÉ] PASS | 28 639 lignes, 0 vulnérabilité Medium/High ; 3 Low ; 0 `#nosec` |
| Frontend TypeScript | [VÉRIFIÉ] PASS | `npx tsc --noEmit`, exit code 0 |
| Tests frontend | [VÉRIFIÉ] PASS | 47 fichiers, 220 tests, 0 échec |
| Tests backend complets | [VÉRIFIÉ] PASS | `pytest -q -p no:cacheprovider --basetemp %TEMP%\\edunova-audit-pytest-20261214` : **1 613 passed, 0 failed**, 2 avertissements de dépréciation, 206,12 s. |
| Build Vite | [NON EXÉCUTÉ] | Le script `npm run build` régénère `frontend/styled-system/**`, déjà modifié avant l'audit. Exécution évitée pour ne pas écraser/perturber les modifications préexistantes. |
| pip-audit | [NON EXÉCUTÉ DANS CETTE PASSE] | Les rapports historiques ne sont pas considérés comme preuve d'état courant. |
| Navigateur / parcours complet | [NON EXÉCUTÉ] | L'API locale /health répond OK sur base temporaire ; pas de test navigateur end-to-end réalisé. |

## 2. Points forts vérifiés

- Architecture backend par contextes et couches, use cases/interfaces, DI centralisée : `src/academic`, `src/identity`, `src/tenancy`, `src/billing`, `src/presentation/api/container.py`.
- Isolation tenant vérifiée au niveau de `get_tenant_context` (tenant actif + membership actif) et contrôles RBAC basés sur la table memberships dans `dependencies/auth.py`.
- Authentification : JWT, Argon2, refresh token rotation, MFA/TOTP, Google identity présents ; leur robustesse opérationnelle doit rester testée.
- Protection API : CORS restreint par environnement, en-têtes de sécurité, CSP non-HTML et Cache-Control no-store dans `app.py`.
- Concurrence métier : contrôles de version attendue pour délibérations et dossiers ; tests multiprocessus présents.
- Facturation : idempotency key, correction par contre-écriture, montants Decimal, USD/CDF et restrictions de rôle.
- Migrations SQLite ordonnées et protégées par SAVEPOINT ; refus d'initialiser une base existante avec tables sans historique de migrations.

## 3. Anomalies / risques

| ID | Gravité | Constat | Preuve | Action |
|---|---|---|---|---|
| TECH-01 | P1 sécurité | L'endpoint `GET /announcements/published` calcule l'audience avec `current_user.role` (rôle global user), tandis que les autorisations métier sont ailleurs basées sur `membership.role`. L'endpoint vérifie le tenant actif, mais ne demande pas le rôle d'adhésion pour filtrer les audiences. En cas de divergence rôle global / rôle dans le tenant, la visibilité peut être incorrecte. | `src/presentation/api/routes/communications.py`, fonction `list_published_announcements`; `src/communications/application/use_cases/list_announcements.py`; `dependencies/auth.py` | Remplacer par `get_active_membership_role` et ajouter un test HTTP où rôle global et rôle tenant diffèrent (PARENT vs ADMIN/TEACHER). |
| TECH-02 | P1 exploitation | `start_backend.ps1` pointe encore vers `F:\\EduNova` alors que le dépôt actif est `E:\\EduNova-projet`. Le script peut démarrer une autre copie ou échouer. | `start_backend.ps1`, variable `$ProjectRoot` | Remplacer le chemin fixe par le dossier du script (`$PSScriptRoot`) et vérifier tous les scripts .ps1/.bat. Aucun changement effectué. |
| TECH-03 | P1 disponibilité/sécurité | Le rate limiter est local au processus et non partagé entre workers/instances ; un attaquant peut répartir les tentatives sur plusieurs workers si le déploiement est multiprocessus. | `src/identity/infrastructure/security/in_memory_rate_limiter.py`, `container.py` | Backend partagé atomique (Redis/DB) ou limitation explicite d'un seul worker, plus monitoring. |
| TECH-04 | P1 SaaS | Le produit repose sur SQLite et un fichier de base par configuration ; le mode multi-tenant applicatif existe, mais pas de preuve d'une architecture de stockage/backup multi-instance. Contention et limites de montée en charge non mesurées. | `SQLiteDatabase`, `pyproject.toml`, `Settings` | Test de charge multi-écoles, WAL, stratégie de sauvegarde/restauration, limites de verrouillage ; décider quand migrer vers PostgreSQL. |
| TECH-05 | P1 données | Le démarrage de `run_backend.ps1` active un seed de développement et fixe un identifiant admin/mot de passe de démonstration ; ce script doit rester strictement local. | `run_backend.ps1`, `Settings.from_environment`, `container.py` | Ajouter un garde-fou explicite contre l'exposition réseau et documenter le caractère jetable du seed ; ne jamais réutiliser ces identifiants. |
| TECH-06 | P2 import | `CommitStudentImport` traite les lignes individuellement et conserve les réussites même si certaines échouent ; ce n'est pas un import atomique global. Le preview ne transporte que cinq champs. | `src/academic/application/use_cases/student_import.py` | Documenter la sémantique partielle, produire un rapport téléchargeable, ajouter reprise/idempotence et mapping configurable. |
| TECH-07 | P2 build | Les fichiers générés `frontend/styled-system/**` sont déjà modifiés dans l'arbre de travail initial ; un build peut les régénérer. | `git status` initial | Isoler les sorties générées, vérifier reproductibilité et éviter de mélanger artefacts et changements métier. |
| TECH-08 | P2 intégrations | Les fournisseurs de notification et paiement apparaissent dans le container/configuration, mais les flux d'annonce et les paiements mobiles RDC n'ont pas été prouvés de bout en bout. | `container.py`, `Settings`, `communications.py`, routes billing | Contrats, webhooks signés, idempotence fournisseur, retries, rapprochement et tests sandbox. |
| TECH-09 | P2 audit | L'API d'audit lue couvre les événements de cycle de vie ; les accès aux données sensibles, exports et consultation des bulletins ne sont pas prouvés comme audités. | `routes/audit.py` | Journal d'accès, rétention, export signé et alertes. |
| TECH-10 | P2 qualité | MyPy passe mais émet des notes signalant des corps de fonctions non typés non contrôlés par défaut. | Sortie MyPy | Ajouter progressivement `--check-untyped-defs`, puis réduire les zones non typées. |

## 4. Risque opérationnel du dépôt local

- [VÉRIFIÉ] Au démarrage, Git signalait des modifications sous `frontend/styled-system/**` et trois fichiers de logs non suivis. Elles préexistaient à la branche d'audit.
- [VÉRIFIÉ] La branche d'audit a été créée à partir du HEAD local existant, sans reset/stash/clean.
- [VÉRIFIÉ] Les fichiers d'audit sont créés uniquement sous `docs/audit/`.
- [VÉRIFIÉ] L'API smoke test a été démarrée sur le port 18017 et a répondu `{"status":"ok","application":"EduNova"}` avec une base temporaire dans %TEMP%, seed de test isolé.
- [VÉRIFIÉ] Aucune base locale `edunova.db`, `edunova_runtime.db`, `edunova_test.db` ou `.edunova/audit.sqlite3` n'a été utilisée par le smoke test.

## 5. Limites

Ce rapport ne certifie pas une revue de pénétration, une conformité juridique, une capacité de charge, la restauration d'une sauvegarde ou la sécurité d'une infrastructure cloud. Le score technique ne doit pas être assimilé à une certification.
