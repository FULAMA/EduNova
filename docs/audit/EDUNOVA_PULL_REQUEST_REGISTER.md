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

---

## 3. Mise à jour 2025-12-09 — Vérification PHASE D (`feat/stabilization-phase-b`)

Re-vérification indépendante de l'intégralité des PR ouvertes (23 au 2025-12-09, `#23` à `#34` incluses), par analyse `git rev-list` / `git cherry` / `git diff main...origin/<branche>` et sondage des fonctionnalités dans `main` local (148 commits d'avance sur `origin/main`).

### 3.1 PR ouvertes dont le contenu est déjà intégralement présent dans `main`

Vérifié par `git rev-list --count main..origin/<branche>` = 0 (ou contenu absorbé par fusion squash vérifiée par sondage de fichiers/migrations) :

| PR | Titre | Preuve d'absorption dans `main` | Décision |
|---|---|---|---|
| #24 | Implement priority lifecycle & enrollment slices | 0 commit hors `main` | SUPERSEDÉE — à clôturer après validation humaine |
| #26 | Harmonize EduNova interface and accessibility | 0 commit hors `main` | SUPERSEDÉE — à clôturer après validation humaine |
| #27 | Initial functional, market and UX audit | 0 commit hors `main` | SUPERSEDÉE — à clôturer après validation humaine |
| #28 | Specify EduNova V1 and field validation | 0 commit hors `main` | SUPERSEDÉE — à clôturer après validation humaine |
| #30 | Stabilize teacher assignment revocation | 0 commit hors `main` | SUPERSEDÉE — à clôturer après validation humaine |
| #32 | Docs plan safe enrollment lifecycle integration | 0 commit hors `main` | SUPERSEDÉE — à clôturer après validation humaine |
| #34 | Rendre les transferts internes atomiques (rebased) | 0 commit hors `main` ; contrat `transfer_atomically` présent dans `enrollment_repository.py` | SUPERSEDÉE — à clôturer après validation humaine |
| #16 | Academic calendars (CONFLICTING) | Routes `academic_calendars.py` + migration `048` dans `main` | SUPERSEDÉE (cf. §1 : intégrée en pile consolidée) |
| #18 / #19 | School profile + validation email | `src/school/` complet, migrations `049`/`050`, regex email dans `school_profile.py` | SUPERSEDÉE (intégrée en pile consolidée) |
| #9 / #8 | Fee applicability / snapshots | `snapshots` + `applicab*` dans `src/billing/` | SUPERSEDÉE (dépassée par #10/#4, cf. §1) |
| #3 | Soldes multidevises | `Money`/`Currency` dans `src/billing/domain/money.py` | SUPERSEDÉE (intégrée `574d560`) |
| #6 | Rejet secrets JWT faibles | `_MINIMUM_JWT_SECRET_LENGTH = 32` + rejet dans `settings.py` | SUPERSEDÉE (dépassée par #12) |
| #5 | Chemin base via env | `EDUNOVA_DATABASE_PATH` dans `settings.py` | SUPERSEDÉE (dépassée par #11) |
| #2 | Déps Google/PDF | `google-auth`, `fpdf2`, `types-fpdf2` déjà dans `pyproject.toml` | SUPERSEDÉE (fusion = régression de versions) |
| #1 | Security hardening (devin) | En-têtes sécurité (`add_security_headers`), rate limiter, 2FA, JWT durci déjà dans `main` | SUPERSEDÉE (implémentation équivalente déjà en place) |
| #29 | Teacher assignment authorization | Wiring `get_revoke_teacher_assignment_use_case` présent (`app.py:114,475`) | SUPERSEDÉE |
| #31 | Diagnostic révocation enseignants | Branche de diagnostic (5 commits de test) ; la révocation fonctionne dans `main` avec tests d'intégration | SUPERSEDÉE / obsolète |
| #33 | Transferts atomiques (non rebased) | Doublon de #34 ; 3/5 patches équivalents, reste dépassé par `main` | SUPERSEDÉE |

### 3.2 PR à conserver séparément

| PR | Titre | Décision |
|---|---|---|
| #21 | Prototype Rust/C (moyenne académique, ABI C) | **À CONSERVER SÉPARÉMENT** — 18 commits hors `main`, prototype isolé ; ne pas intégrer au cœur Python tant que valeur/performance/coût non démontrés (cf. #20) |
| #22 | DDD lifecycle gaps (implémentation parallèle) | **CHEVAUCHEMENT MAJEUR** — l'essentiel a été intégré en consolidation (`f0111d9`, migration `051`) ; le delta résiduel (73 fichiers, +3907) recoupe des travaux postérieurs de `main` (migrations `052`–`055`). Toute re-fusion exigerait un arbitrage humain ligne à ligne. Statut recommandé : laisser ouverte pour référence ou clôturer avec renvoi au registre §1 |

### 3.3 Rappel

Aucune PR ne sera clôturée ni fusionnée automatiquement : les statuts ci-dessus sont des recommandations soumises à validation humaine. Aucun push direct sur `main` n'a été effectué.

---

## 4. Mise à jour — PR de correction ouverte (`fix/deliberation-idempotence`)

| PR | Objectif | Branche | Dépendances | Risques | Tests | Décision | État |
|---|---|---|---|---|---|---|---|
| #36 | Idempotence de la préparation de délibération (le 2e appel `GET .../deliberation` renvoyait 500 par violation UNIQUE) | `fix/deliberation-idempotence` (`a71697d`) | Aucune (correctif autonome, sans migration) | Faible — retour de l'existant au lieu d'un doublon ; refus explicite si `REJECTED` ; nouvelle délibération si nouvelle version du dossier | 7/7 unitaires (3 nouveaux) · 119 integration/unitaires academic · MyPy 0 · Ruff 0 · Bandit 0 · CI `edunova-check` **verte** (run 49131889736) | ACCEPTABLE — prête pour revue humaine | Ouverte, en attente de fusion manuelle |

Découverte : anomalie identifiée pendant la validation de bout en bout des portails (peuplement de démonstration), documentée dans `EDUNOVA_TECHNICAL_AUDIT.md` §5.
