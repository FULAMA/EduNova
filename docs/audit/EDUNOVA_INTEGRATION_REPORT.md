# Rapport d'Intégration et Journal des Changements — EduNova

- **Branche de consolidation** : `stabilization/audit-and-consolidation`
- **Point de départ** : `origin/main` (`d0fc098`)
- **Historique préservé sans altération** :
  - `main` local : `7de2882` (intact)
  - `wip/local-snapshot-2026-12-04` : `cd6eaaa` (instantané complet du WIP local hors dossier `EduNova/`)
  - Bases protégées `edunova.db` et `edunova_dev.db` : intactes à la version `046`

---

## 1. Journal Chronologique des Commits d'Intégration

1. **`0d0138e` — `fix(stabilization): resolve baseline MyPy, Bandit, FK mismatch, and test regressions`**
   - Réécriture de `src/infrastructure/repositories/sqlite_enrollment_repository.py` sur `SQLiteDatabase.connect()` (fin de l'import cassé `sqlite_base_repository`).
   - Ajout de `src/academic/application/dto/ai_pedagogical.py` et typage strict des réponses dans `ai_pedagogical.py` et `students.py`.
   - Ajout de `migration_047_enrollments_tenant_integrity.py` (clés étrangères composites `(tenant_id, ...)` sur `enrollments`).
   - Suppression des requêtes SQL f-string dans `src/billing/infrastructure/sqlite_repository.py` et `src/infrastructure/repositories/sqlite_grade_dispute_repository.py` (4 `B608` -> `0`).
   - Remplacement d'`urllib.request.urlopen` avec `?key=` par `http.client.HTTPSConnection` + en-tête `x-goog-api-key` dans `pedagogical_ai_service.py` (`B310` -> `0`).
   - *Vérification étape* : `compileall` OK, `mypy` (502 fichiers) 0 erreur, `ruff` 0 erreur, `bandit -r src -ll` 0 issue, `pytest` : 1479 passed.

2. **`a601a4d` — `fix(security): harden CORS, 2FA ownership, grade dispute RBAC/IDOR, and API headers`**
   - Intégration de `origin/security/edunova-hardening-2026-11-21` (2FA setup/verify strictement limité au propriétaire sans ré-enrôlement silencieux).
   - Durcissement `grade_disputes.py` via `get_active_membership_role` et `get_student_user_link_repository` (prévention IDOR `STUDENT`/`PARENT` + rejet rôles non autorisés).
   - Restriction CORS `allow_origin_regex` aux environnements `development` / `test`, et ajout des en-têtes `Content-Security-Policy` + `Cache-Control: no-store` sur réponses API non-HTML (repris de PR #1).
   - Correction `Enrollment.transfer()` (`UUID()` -> `uuid4()`), suppression des doublons `src/features/dashboard/components/DashboardHeader`.

3. **`aa1cd1a` — `feat(academic,school): integrate PR #16, #18, and #19 with migrations 048-050`**
   - Intégration consolidée des calendriers académiques (`PR #16`), profil établissement + audit immuable (`PR #18`) et validation regex email (`PR #19` alignée domaine + schéma Pydantic).
   - Renumérotation des migrations `039..041 -> 048..050` et de leurs tests associés ; création des `__init__.py` sous `src/school/`.
   - Fusion de `.github/workflows/edunova-ci.yml` avec Node 22 / `npm ci` / `npx tsc --noEmit` / `npm test` / `npm run build` tout en conservant `mypy --explicit-package-bases src tools/edunova`.
   - *Vérification étape* : `mypy` (525 fichiers) 0 erreur, `ruff` 0, `bandit` 0, `pytest` : 1509 passed.

4. **`574d560` — `feat(billing): integrate PR #3 currency balances and exact decimal fixes`**
   - Ajout de `CurrencyBalance`, `BillingService.calculate_balances` (compatible `REVERSED` et `AMENDED`), `CurrencyBalanceResponse`, `BillingSummaryResponse.balances` et `finance.service.ts`.
   - Reprise de `97aad1f` (calcul décimal exact dans `record_payment`) et `726fc95` (test d'isolation facturation inter-tenant).
   - *Vérification étape* : `mypy` (525 fichiers) 0, `ruff` 0, `bandit` 0, `pytest` billing : 21 passed ; frontend `FinancePage.test.tsx` : 2 passed.

5. **`f0111d9` — `feat(lifecycle): integrate PR #22 business lifecycles with migration 051`**
   - Intégration des contrats de cycles de vie métier et journal immuable `lifecycle_audit_events`, migration renumérotée `047 -> 051`.
   - Résolution des conflits `AcademicPeriod` (`status` puis `academic_calendar_id`) et `SQLiteAcademicPeriodRepository.save()` (`INSERT`/`UPDATE` séparés pour compatibilité trigger `048`).
   - Injection du rôle de membership actif (`get_active_membership_role`) au lieu de `current_user.role` dans `academic_catalogues.py`, `academic_records.py`, `billing.py` et `report_cards.py`.
   - Harmonisation `__post_init__` (`Tenant`, `Membership`, `User`, `Student`) et repli conservateur sur lecture SQLite si `active = 0` legacy.
   - Conservation des requêtes SQL statiques dans `sqlite_repository.py` (0 Bandit B608).
   - *Vérifications étape* : `mypy` (529 fichiers) 0, `ruff` 0, `bandit` 0, `pytest` : 1529 passed ; essai upgrade copie temporaire `edunova.db` `046 -> 051` : 51 migrations appliquées, `PRAGMA foreign_key_check` = 0 erreur.

6. **`c79059b` — `docs(architecture): integrate PR #20 Rust/C pre-adoption audit`**
   - Ajout de `docs/architecture/AUDIT_PREALABLE_RUST_C.md` (PR #20) ; le prototype PR #21 reste isolé sur sa branche distante.

7. **`3ea0435` — `fix(frontend): restore missing PageHeader, portals.css, and StudentAccountPanel referenced on main`**
   - Restauration des 3 modules frontend importés par `ParentPortalPage.tsx` et `StudentDetailPage.tsx` sur `origin/main` mais absents du suivi Git amont.
   - *Vérification étape* : `npx tsc --noEmit` OK, `npm test` : 46 fichiers / 211 tests passed, `npm run build` OK (`vite build` 2.46s).

8. **Audit & Documentation finale**
   - Création des 7 livrables dans `docs/audit/` et mise à jour de `README.md`.

---

## 2. Mise à jour 2025-12-09 — Session `feat/stabilization-phase-b`

- **État initial** : `main` locale 148 commits en avance sur `origin/main` (non poussée) ; 1 erreur MyPy (F811), 14 erreurs Ruff, 1 alerte Bandit B608, pip-audit non exécuté au tour courant.
- **Branches créées** : `feat/stabilization-phase-b` (depuis `main` `466b7d4`).
- **Corrections réalisées** : commit `b8c907a` — doublon de contrat `transfer_atomically`, lint (imports/variables), requête SQL dynamique remplacée par requête statique paramétrée. 7 fichiers, +21/−25.
- **PR intégrées cette session** : aucune fusion automatique — 19 PR ouvertes re-vérifiées comme déjà absorbées dans `main` (registre §3), recommandations de clôture soumises à validation humaine.
- **PR non intégrées et justification** : #21 (prototype Rust/C, à conserver séparément) ; #22 (chevauchement majeur avec la consolidation déjà en `main`, arbitrage humain requis).
- **Résultats des tests** : compileall OK · MyPy 0 erreur (561 fichiers) · Ruff 0 erreur · Bandit 0 alerte moyenne+ · pip-audit aucune vulnérabilité · **1569 tests passés** (288 s) · sous-ensemble sécurité/unitaires 1192 passés (104 s) · migrations : chaîne 001→055 OK sur base temporaire, intégrité OK, 0 violation FK, idempotence OK.
- **État de la CI** : dernier run `origin/main` success ; CI de la branche à déclencher par push de branche (jamais de push direct `main`).
- **Risques résiduels** : rate limiter en mémoire (non persistant) ; artefacts générés `frontend/styled-system/` non committés ; PR #22 delta résiduel non arbitré.
- **Prochaines actions** : validation humaine puis (1) push de `feat/stabilization-phase-b` + PR de consolidation vers `main` ; (2) clôture des PR supersédées ; (3) arbitrage PR #22 ; (4) évaluation du prototype #21 hors chemin critique.

---

## 3. Mise à jour — Correctif idempotence délibération (PR #36)

- **Contexte** : découverte pendant la validation de bout en bout des portails (peuplement de démonstration sur `edunova_test.db`).
- **Problème découvert** : `GET /academic-records/{sid}/{pid}/deliberation` renvoyait 500 au second appel (`sqlite3.IntegrityError` — UNIQUE sur `academic_deliberations`), faute de gestion d'idempotence dans `PrepareDeliberation`.
- **Correction réalisée** : commit `a71697d` sur `fix/deliberation-idempotence` — retour de la délibération existante pour la même version de dossier, `ValueError` explicite si rejetée, nouvelle délibération si nouvelle version du dossier ; nouvelle méthode de contrat `DeliberationRepository.find_for_record` + implémentation SQLite ; 3 tests unitaires nouveaux. 5 fichiers, +144/−1.
- **Résultats des tests** : 7/7 unitaires prepare_deliberation · 119 tests unitaires+intégration academic · MyPy 0 (472 fichiers) · Ruff 0 · Bandit 0 · vérification réelle sur `ApplicationContainer(':memory:')` (double appel → même délibération).
- **État de la CI** : PR #36 `edunova-check` **verte** (run 49131889736, 4 min 26 s). PR de consolidation #35 également verte (run 48956101114).
- **Risques résiduels** : inchangés (cf. §2) ; le serveur local de démonstration (port 8017) tourne encore sur le code antérieur au correctif — redémarrage nécessaire pour le tester en direct.
- **Prochaines actions** (validation humaine requise) : (1) revue + fusion PR #36 ; (2) fusion PR #35 ; (3) clôture des 19 PR supersédées ; (4) arbitrage PR #22 ; (5) prototype #21 conservé séparément.
