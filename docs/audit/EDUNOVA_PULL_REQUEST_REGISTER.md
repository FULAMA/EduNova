# Registre d'Audit des Pull Requests et Branches — EduNova (`FULAMA/EduNova`)

Toutes les Pull Requests listées sur GitHub (`#1` à `#22`) ainsi que les branches actives non fusionnées ont été inspectées (objectif, diff réel depuis leur `merge-base`, conflits, dépendances, cohérence métier/architecturale et tests).

> **Rappel sécurité** : Aucune PR n'a été fusionnée automatiquement sur `main`. Les contributions validées et corrigées sont intégrées progressivement sur la branche isolée `stabilization/audit-and-consolidation`.

---

## 1. Classification Synthétique des Pull Requests (`#1` – `#22`)

| PR | Branche source (`head -> base`) | État GitHub | Classification Audit | Décision / Action prise |
|---|---|---|---|---|
| **#22** | `feat/ddd-lifecycle-gaps -> main` | OPEN | **ACCEPTABLE APRÈS CORRECTION** | **Intégrée (`f0111d9`)** avec renumérotation migration `047 -> 051`, fusion `AcademicPeriod` (`academic_calendar_id` + `status`), `get_active_membership_role` au lieu de `current_user.role`, cohérence `__post_init__` / dépôts SQLite, SQL statique sans `B608`, et `INSERT`/`UPDATE` explicite évitant le conflit trigger `048`. |
| **#21** | `feat/academic-average-native-poc -> main` | OPEN | **À CONSERVER SÉPARÉMENT** | **Non intégrée** dans le cœur Python. Prototype/expérimentation isolée Rust/C ABI à évaluer hors chemin critique. |
| **#20** | `docs/native-components-rust-c-audit -> main` | OPEN | **ACCEPTABLE** | **Intégrée (`c79059b`)** (`docs/architecture/AUDIT_PREALABLE_RUST_C.md`). |
| **#19** | `fix/school-profile-email-validation -> feat/school-profile-domain` | OPEN | **ACCEPTABLE APRÈS CORRECTION** | **Intégrée (`aa1cd1a`)** en pile consolidée `#16 + #18 + #19` ; validation regex alignée aussi au domaine `SchoolProfile`. |
| **#18** | `feat/school-profile-domain -> feat/academic-calendar-domain` | OPEN | **ACCEPTABLE APRÈS CORRECTION** | **Intégrée (`aa1cd1a`)** en pile consolidée avec renumérotation migrations `040/041 -> 049/050` et résolution 3-way de `container.py`, `app.py`, `dependencies/__init__.py`. |
| **#17** | `test/academic-calendar-invariants -> feat/academic-calendar-domain` | CLOSED | **REJETÉE / FERMÉE** | Déjà fermée sur GitHub ; ses tests d'invariants de calendrier ont été repris dans #16. |
| **#16** | `feat/academic-calendar-domain -> main` | OPEN | **ACCEPTABLE APRÈS CORRECTION** | **Intégrée (`aa1cd1a`)** avec renumérotation migration `039 -> 048` et fusion 3-way sur CI (`.github/workflows/edunova-ci.yml`) en conservant `--explicit-package-bases src tools/edunova`. |
| **#15** | `feat/school-autonomy-foundation -> main` | MERGED | Déjà sur `main` | Aucune action requise. |
| **#14** | `fix/mypy-test-double-contracts -> main` | MERGED | Déjà sur `main` | Aucune action requise. |
| **#13** | `hardening/billing-payment-immutability -> main` | MERGED | Déjà sur `main` | Aucune action requise. |
| **#12** | `security/jwt-staging-production-hardening -> maintenance/...` | MERGED | Déjà sur `main` (via #4/#11/#12) | Aucune action requise. |
| **#11** | `fix/database-path-env-stable -> maintenance/...` | MERGED | Déjà sur `main` | Aucune action requise. |
| **#10** | `fix/billing-applicability-clean-stack -> maintenance/...` | MERGED | Déjà sur `main` | Aucune action requise. |
| **#9** | `fix/billing-fee-applicability -> fix/billing-immutable-fee-snapshots` | OPEN | **REJETÉE (obsolète / remplacée)** | Déjà intégrée et dépassée sur `main` par la PR #10 (`fix/billing-applicability-clean-stack`). |
| **#8** | `fix/billing-immutable-fee-snapshots -> maintenance/...` | OPEN | **REJETÉE (obsolète / remplacée)** | Déjà intégrée et dépassée sur `main` par #10 et #4. |
| **#7** | `security/student-account-link-validation -> maintenance/...` | MERGED | Déjà sur `main` | Aucune action requise. |
| **#6** | `security/reject-weak-production-jwt-secrets -> maintenance/...` | OPEN | **REJETÉE (obsolète / remplacée)** | Supercédée sur `main` par PR #12 (`security/jwt-staging-production-hardening`). |
| **#5** | `fix/database-path-env -> maintenance/...` | OPEN | **REJETÉE (obsolète / remplacée)** | Supercédée sur `main` par PR #11 (`fix/database-path-env-stable`). |
| **#4** | `maintenance/edunova-mypy-cleanup -> main` | MERGED | Déjà sur `main` | Aucune action requise. |
| **#3** | `feature/edunova-financial-balances -> main` | OPEN | **ACCEPTABLE APRÈS CORRECTION** | **Intégrée (`574d560`)** avec compatibilité `ReceiptStatus.AMENDED` et combinée aux correctifs exact-Decimal (`97aad1f`) + isolation (`726fc95`). |
| **#2** | `maintenance/mypy-runtime-stubs -> main` | OPEN | **REJETÉE (obsolète / régression)** | `pyproject.toml` sur `main` contient déjà `google-auth`, `fpdf2`, `types-fpdf2` avec des versions plus récentes (`PyJWT==2.15.0`, `pytest==9.0.3`, `bandit==1.9.4`). Fusionner #2 rétrograderait les dépendances. |
| **#1** | `devin/1788772404-security-hardening -> main` | OPEN | **REJETÉE (architecture antérieure)** | Branche pré-DDD de sept. 2026 ; ses protections (CORS, rate limiting, JWT, rôles) existent déjà dans les bounded contexts actuels. Seuls les en-têtes `Content-Security-Policy` et `Cache-Control: no-store` ont été extraits proprement en `a601a4d`. |

---

## 2. Autres Branches Locales / Distantes Analysées

| Branche | Contenu principal | Statut / Action |
|---|---|---|
| `origin/security/edunova-hardening-2026-11-21` | Propriété 2FA (`/auth/2fa/setup`, `/auth/2fa/verify`) + non-réenrôlement | **Intégrée (`a601a4d`)** |
| `origin/audit/financial-workflow` | Calcul décimal exact (`97aad1f`), tests d'isolation multi-tenant (`726fc95`), schéma concurrent `ChargeBalanceResponse` | **Partiellement intégrée (`574d560`)** : `97aad1f` et `726fc95` repris ; `ChargeBalanceResponse` écarté car incompatible avec le contrat `balances` de PR #3 |
| `main` (local `7de2882`) + `wip/local-snapshot-2026-12-04` (`cd6eaaa`) | Correctifs valides (`Enrollment.transfer()`, CORS dev, IDOR `grade_disputes`) + chantier inachevé Features 8-10 (migrations `050-055`, appels `self._db.fetch_one`/`row.get` cassés sur `SQLiteDatabase`) + composants frontend manquants sur `origin/main` | **Correctifs & composants frontend manquants (`PageHeader`, `portals.css`, `StudentAccountPanel`) repris** ; chantier inachevé **conservé séparément** sur `wip/local-snapshot-2026-12-04` pour une future PR dédiée |
