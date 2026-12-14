# PHASE 3.0 — RAPPORT D'INSPECTION PRÉALABLE

Statut : inspection seule. Aucune implémentation réalisée.
Date : session Phase 3.0. Lignée audité : `fix/deliberation-idempotence` (#36).

---

## 1. État Git initial

| Élément | Valeur |
|---|---|
| Dépôt de travail | `E:/EduNova-projet` (remote `FULAMA/EduNova`) |
| Branche courante | `fix/deliberation-idempotence` |
| Commit de référence | `79d27c3` — `docs(audit): register PR #36 and update integration report` |
| Synchronisation | à jour avec `origin/fix/deliberation-idempotence` |
| Branche cible | `fix/security-rbac-integrity-phase-3` — **n'existe pas encore** (vérifié), création proposée au début de la 3.1 |
| Modifications non commitées | `docs/audit/EDUNOVA_INTEGRATION_REPORT.md`, `docs/audit/EDUNOVA_PULL_REQUEST_REGISTER.md` (docs), artefacts générés `frontend/styled-system/*` (sorties de build Panda CSS, à exclure de tout commit), 3 logs non suivis (`ci_watch_35.log`, `pip_audit_phase_b.log`, `pytest_phase_b.log`) |
| Fichiers source métier modifiés | **aucun** |

## 2. Bases de données — inventaire (aucune opération effectuée)

| Fichier | Présence | Traitement |
|---|---|---|
| `edunova.db` (racine) | présent (684 Ko) | INTERDIT de lecture/écriture/migration |
| `edunova_dev.db` | absent de la racine | n/a |
| `edunova_test.db` (racine) | présent (729 Ko) | INTERDIT |
| `.mypy_cache/**/*.db` | artefacts de cache MyPy | non concernés |

Tous les tests de migration/concurrence de la Phase 3 utiliseront des bases SQLite créées par le test lui-même dans `tempfile.mkdtemp()`, nettoyées par le test. Aucun chemin de base ne sera déduit dynamiquement sans vérification.

## 3. Architecture existante (couches concernées)

- **Presentation** : `src/presentation/api/routes/billing.py`, `memberships.py` ; dépendances d'autorisation dans `src/presentation/api/dependencies/auth.py` (`FINANCE_ROLES`, `FINANCE_MANAGEMENT_ROLES`, `require_role`, `require_finance_role`, `require_finance_manager_role`, `get_tenant_context`, `get_active_membership_role`).
- **Application** : `src/billing/application/service.py` (toutes les méthodes financières acceptent `actor_role` et le propagent au domaine) ; `src/tenancy/application/use_cases/manage_membership_lifecycle.py` (modèle : transitions auditées + protection anti-self-lockout).
- **Domaine** : `src/billing/domain/entities.py` (`Charge.apply_payment`, `Charge._close`, `FeeType`, événements `create_lifecycle_event` avec `allowed_roles`) ; `src/tenancy/domain/entities/membership.py` (`MembershipRole` 7 rôles canoniques + alias `TEACHER→PROF`, machine à états `_transition` avec `allowed_roles` et `lifecycle_event`).
- **Infrastructure** : `src/billing/infrastructure/sqlite_repository.py` (événements d'audit persistés via `SQLiteLifecycleAuditRepository.save_event`) ; `src/tenancy/infrastructure/repositories/sqlite_membership_repository.py` (`_save` : INSERT sans événement / **UPDATE + événement d'audit** si `lifecycle_event` est défini — mécanisme directement réutilisable pour un changement de rôle) ; `src/infrastructure/repositories/sqlite_deliberation_repository.py` ; `src/infrastructure/repositories/sqlite_report_card_repository.py:164` (pattern de référence `except sqlite3.IntegrityError`) ; `src/infrastructure/persistence/database.py` (connexions, `PRAGMA foreign_keys=ON`) ; `src/infrastructure/persistence/migrations/runner.py` (SAVEPOINT + rollback).
- **Frontend** : `frontend/src/features/auth/permissions.ts` (matrice modules + `canManageFeeCatalog`) ; `frontend/src/features/finance/FinancePage.tsx` (formulaires création de charge et correction de paiement visibles à tous les rôles financiers) ; tests `FinancePage.test.tsx`, `permissions.test.ts`.

## 4. Constats validés par rapport aux décisions métier (section 3 du protocole)

| Décision | État du code | Écart |
|---|---|---|
| CASHIER ne crée pas de charge | `POST /billing/charges` derrière `_finance` (A,D,ACC,**CA**) — `billing.py:43,82` | **ÉCART R1** |
| CASHIER ne corrige/annule pas un paiement | `POST /billing/payments/{id}/correction` derrière `_finance` (`billing.py:354`) ; événement domaine `PAYMENT CORRECTED` autorise CASHIER (`sqlite_repository.py:~864`) | **ÉCART R1** |
| CASHIER encaisse | `POST /billing/payments` derrière `_finance` ; `apply_payment` et événement `PAYMENT CONFIRMED` incluent CASHIER (`entities.py:91`, `sqlite_repository.py:~524`) | Conforme — **à conserver** (la transition de statut de charge déclenchée par un encaissement légitime l'inclusion de CASHIER) |
| Fee-types A,D | `require_finance_manager_role()` partout (`billing.py:269-322`) ; domaine `allowed_roles={ADMIN,DIRECTION}` (`entities.py:139,245`) ; tests CASHIER→403 existants | Conforme |
| Annuler/abandonner charge A,D | `require_role("ADMIN","DIRECTION")` (`billing.py:92,119`) ; `Charge._close` A,D | Conforme |
| Attribution rôles A,D uniquement | Aucun endpoint d'attribution ; `memberships.py` = statut seul ; provisioning public = ADMIN sur tenant neuf ; `POST /auth/register` force `role="STUDENT"` | Fonctionnalité à créer (3.2) — aucun chemin d'escalade existant |
| CHECK DB sur `memberships.role` | `migration_013_memberships.py:21` : `role TEXT NOT NULL` sans CHECK | Migration 056 à préparer (3.4) |
| Idempotence concurrentielle délibérations | `save()` ne capture pas `IntegrityError` ; route ne gère que `ValueError` → 500 ; contrainte `UNIQUE (tenant_id, student_id, academic_period_id, record_version, version)` depuis migration 028 | Correctif 3.3, sans migration |

## 5. Fichiers concernés par sous-phase

### 3.1 — RBAC financier
- `src/presentation/api/dependencies/auth.py` : ajout `FINANCE_ENTRY_ROLES = ("ADMIN","DIRECTION","ACCOUNTANT")` + factory `require_finance_entry_role()`.
- `src/presentation/api/routes/billing.py` : `POST /charges` et `POST /payments/{id}/correction` → entry roles.
- `src/billing/infrastructure/sqlite_repository.py` : retirer CASHIER du set `PAYMENT CORRECTED` (~ligne 864). **Ne pas toucher** aux sets `PAYMENT CONFIRMED` (~524) et transition CHARGE pendant encaissement (~847) ni `apply_payment` (`entities.py:91`) — inclusion de CASHIER légitime (encaissement).
- `frontend/src/features/auth/permissions.ts` : `canCreateCharges`, `canCorrectPayments` (A,D,ACC).
- `frontend/src/features/finance/FinancePage.tsx` : masquer formulaires charge/correction pour CASHIER.
- Tests : nouveau `tests/integration/test_billing_rbac_http.py` (matrice complète) ; adaptation `FinancePage.test.tsx`.

### 3.2 — Attribution de rôles
- Nouveau use case `src/tenancy/application/use_cases/assign_membership_role.py` : acteurs A,D ; cible membership du **même tenant** (contrôle obligatoire car `MembershipRepository.find_by_id` n'est pas tenant-scoped) ; rôles attribuables limités à ACCOUNTANT/CASHIER ; refus auto-modification (modèle `manage_membership_lifecycle.py:46-48`) ; traçabilité via `create_lifecycle_event` + chemin UPDATE auditée existant de `sqlite_membership_repository._save`.
- `src/presentation/api/routes/memberships.py` + `schemas/membership.py` : `POST /memberships/{id}/role` ; container + overrides `app.py`.
- Tests : `tests/integration/test_membership_role_http.py` (9 cas du protocole).

### 3.3 — Idempotence délibérations
- `src/infrastructure/repositories/sqlite_deliberation_repository.py` : dans `save()`, capture de `sqlite3.IntegrityError` si liée à l'unicité attendue → re-fetch `find_for_record` (retry borné, 1 tentative) → retour de l'existante ; autres erreurs propagées. Aucune migration, contrainte UNIQUE préservée.
- Tests : `tests/unit/infrastructure/repositories/test_sqlite_deliberation_concurrency.py` (threads, base fichier temporaire) ; cas VALIDATED / REJECTED / nouvelle version / erreurs non-unicité.

### 3.4 — CHECK memberships.role
- Nouvelle `migration_056_membership_role_check.py` (prochain numéro libre après 055), rebuild non destructif sur le modèle 053 : copie → drop → rename + CHECK 7 rôles ; détection préalable des valeurs invalides avec **échec explicite** (aucune correction automatique) ; conservation index/FK (inventaire à refaire au moment de l'implémentation).
- Tests : `tests/unit/infrastructure/persistence/migrations/test_migration_056_membership_role_check.py` sur base temporaire (conservation, rejet invalide, rejeu runner, `foreign_key_check`, `integrity_check`).

### 3.5 — Robustesse
- R8 : `src/identity/application/use_cases/refresh_access_token.py` — consommer `jti` avant d'émettre les nouveaux tokens + tests de refresh simultané.
- R4 (rate limiter mémoire), R6 (WAL/busy_timeout), R9 (quota provisioning), R10 (parcours bulletin parent) : **conclusions et plan présentés avant toute modification fonctionnelle**.

## 6. Dépendances et contrats identifiés

- `ApplicationContainer` + `create_app` : tout nouveau use case doit être câblé dans `container.py` et surchargé dans `app.py` (pattern `get_*_use_case`).
- `JwtService(TEST_JWT_SECRET)` + `tests/support/tenant.py::seed_membership` : infrastructure de tests HTTP par rôle (`make_client(role=...)`) réutilisable telle quelle.
- Chaîne de migrations : `schema_migrations` + SAVEPOINT ; la chaîne 001→055 est validée ; 056 s'ajoute en fin de chaîne sans réécriture.
- Normalisation `TEACHER→PROF` : côté application uniquement (`MembershipRole.parse`, `require_role`) — la base ne doit jamais stocker `TEACHER` (à vérifier empiriquement en 3.4 avant le CHECK).

## 7. Risques de régression

| Risque | Sous-phase | Mitigation |
|---|---|---|
| Tests existants CASHIER contredisant la nouvelle matrice (inventaire : `test_billing_http.py:116` = lecture seule OK ; `test_billing_arrears_reminders_http.py:128`, `test_billing_payments_list_http.py:119,184` = consultations OK ; aucun test ne crée de charge ni ne corrige un paiement en CASHIER) | 3.1 | Re-vérifier à l'implémentation ; tout test contredisant la matrice validée sera adapté **avec justification documentée**, jamais supprimé |
| Formulaire de correction testé pour ACCOUNTANT (`test_billing_http.py:71+`) | 3.1 | Conforme à la matrice — inchangé |
| Wiring container/app incomplet pour le use case 3.2 | 3.2 | Test HTTP de bout en bout obligatoire |
| Rebuild memberships (3.4) perdant index/FK | 3.4 | Inventaire PRAGMA avant/après dans le test de migration |
| Course re-fetch vide (3.3) si la transaction concurrente n'est pas visible | 3.3 | Retry unique borné + propagation d'erreur |
| Artefacts `frontend/styled-system/*` déjà modifiés dans l'arbre | toutes | Ne jamais les inclure dans un commit ; ne pas les régénérer inutilement |

## 8. Plan d'exécution et gouvernance

Ordre : 3.1 → 3.2 → 3.3 → 3.4 → 3.5 → 3.6, avec rapport et validation à chaque sous-phase. Aucun commit/push/merge sans autorisation explicite. Branche `fix/security-rbac-integrity-phase-3` créée depuis `79d27c3` par `git switch -c` (opération non destructive : même commit, arbre inchangé, modifications locales conservées) après votre validation.

## 9. Tests à créer ou adapter (récapitulatif)

1. `tests/integration/test_billing_rbac_http.py` — matrice financière complète (9 cas du protocole).
2. `frontend/src/features/finance/FinancePage.test.tsx` + `frontend/src/features/auth/permissions.test.ts` — visibilité CASHIER.
3. `tests/integration/test_membership_role_http.py` — 9 cas d'attribution.
4. `tests/unit/infrastructure/repositories/test_sqlite_deliberation_concurrency.py` — concurrence délibérations.
5. `tests/unit/infrastructure/persistence/migrations/test_migration_056_membership_role_check.py` — CHECK rôle.
6. Tests refresh token concurrent — rotation sûre.

## 10. Attestation

Aucune base modifiée, aucune migration exécutée, aucun commit, aucun push, aucune PR modifiée. Inspection exclusivement en lecture (`git show/log/status`, lectures de fichiers).
