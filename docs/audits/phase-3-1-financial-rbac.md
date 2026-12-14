# Phase 3.1 — Correction RBAC financier — Rapport

Branche : `fix/security-rbac-integrity-phase-3` @ `79d27c391c6809384f7fdc93bb8e5cdd91ba2d6b` (tip de la lignée #36).
Statut : TERMINÉE — en attente de validation explicite avant Phase 3.2.
Aucun commit effectué (non autorisé à ce stade).

## 1. Périmètre modifié

| Fichier | Modification |
|---|---|
| `src/presentation/api/dependencies/auth.py` | Ajout de `FINANCE_ENTRY_ROLES = (ADMIN, DIRECTION, ACCOUNTANT)` et de la dépendance `require_finance_entry_role()`. |
| `src/presentation/api/routes/billing.py` | `POST /charges` et `POST /payments/{id}/correction` passent de `_finance` à `_finance_entry` ; ajout `except PermissionError → 403` dans `correct_payment` (double défense route/domaine). |
| `src/billing/infrastructure/sqlite_repository.py` | Événement de cycle de vie `PAYMENT CONFIRMED → PAYMENT CORRECTED` (~ligne 863) : `allowed_roles` réduit à ADMIN/DIRECTION/ACCOUNTANT (CASHIER retiré). Les ensembles des événements `PAYMENT CONFIRMED` (~523) et (~846) restent inchangés — CASHIER conserve l'encaissement et les transitions associées. |
| `frontend/src/features/auth/permissions.ts` | Ajout de `canCreateCharges` et `canCorrectPayments` (ADMIN, DIRECTION, ACCOUNTANT). |
| `frontend/src/features/finance/FinancePage.tsx` | Masquage des formulaires de création de charge et de correction de paiement pour CASHIER, avec messages informatifs. |
| `tests/integration/test_billing_rbac_http.py` | Nouveau : 10 tests HTTP de la matrice RBAC validée. |
| `tests/integration/test_billing_arrears_reminders_http.py` | `test_record_arrear_reminder_rejects_fully_paid_charge` : rôle de création de charge CASHIER → ACCOUNTANT (voir §4). |
| `tests/integration/test_billing_payments_list_http.py` | `test_list_arrears_detects_overdue_partial_payments` : rôle de création de charge CASHIER → ACCOUNTANT (voir §4). |

## 2. Application de la matrice validée

| Opération | Backend (route) | Backend (domaine) | Frontend |
|---|---|---|---|
| Consulter les finances | `_finance` (A, D, ACC, CA) | — | inchangé |
| Créer une charge | `_finance_entry` (A, D, ACC) | `Charge` / use cases inchangés | `canCreateCharges` |
| Encaisser un paiement | `_finance` (A, D, ACC, CA) | événements `PAYMENT CONFIRMED` conservent CA | inchangé |
| Corriger un paiement | `_finance_entry` + 403 domaine | événement `PAYMENT CORRECTED` sans CA | `canCorrectPayments` |
| Annuler un paiement | via correction (idem) | idem | idem |
| Gérer les types de frais | `require_finance_manager_role()` (A, D) — inchangé | inchangé | inchangé |
| Annuler/abandonner une charge | `require_role("ADMIN", "DIRECTION")` — inchangé | inchangé | inchangé |

Défense en profondeur vérifiée : `create_lifecycle_event` (`src/shared/domain/lifecycle.py`) applique bien `allowed_roles`, donc un CASHIER appelant directement l'API de correction est bloqué deux fois (route 403, puis domaine).

## 3. Résultats des tests (réels)

| Commande | Résultat |
|---|---|
| `.venv/Scripts/python.exe -m pytest tests/integration/test_billing_rbac_http.py -v` | 10 passed |
| `.venv/Scripts/python.exe -m pytest tests/integration/test_billing_http.py tests/integration/test_billing_advanced_http.py tests/integration/test_billing_arrears_reminders_http.py tests/integration/test_billing_payments_list_http.py tests/integration/test_billing_assign_class_http.py tests/integration/test_billing_rbac_http.py tests/unit/billing/ -q` | 65 passed, 0 failed |
| `npx vitest run src/features/auth/permissions.test.ts src/features/auth/permissions.fees.test.ts src/features/finance/FinancePage.test.tsx src/features/finance/FeeCatalogPanel.test.tsx` | 13 passed (4 fichiers) |
| `.venv/Scripts/python.exe -m ruff check` (6 fichiers backend/tests modifiés) | 0 erreur |
| `.venv/Scripts/python.exe -m mypy src/presentation/api/dependencies/auth.py src/presentation/api/routes/billing.py` | Success: no issues found in 2 source files |

Couverture des tests RBAC créés : CASHIER 403 sur charges ; CASHIER encaissement autorisé sur charge existante ; CASHIER 403 sur correction ; CASHIER conserve consultation (fee-types, payments, arrears) ; ACCOUNTANT charges + correction ; ACCOUNTANT 403 sur fee-types (création, publish, archive, assign) ; ADMIN permissions complètes ; DIRECTION charges + catalogue ; PROF/PARENT/STUDENT 403 partout ; contrôle négatif final « aucun privilège additionnel ».

## 4. Ajustements de tests existants (non régressifs)

Deux tests utilisaient un CASHIER pour créer une charge — comportement que la matrice validée interdit désormais (403). L'intention métier de ces tests (rejet de relance sur charge soldée ; détection d'arriérés en retard) n'est pas liée au rôle CASHIER : le rôle de création a été passé à ACCOUNTANT. Aucun assouplissement de contrôle de sécurité.

## 5. Protections respectées

- Aucune base réelle touchée (tests sur `:memory:` uniquement) ; `edunova.db`, `edunova_dev.db`, `edunova_test.db` intacts.
- Aucun commit, push, merge, rebase, reset ; `main` inchangée ; aucune PR modifiée.
- Artefacts `frontend/styled-system/*` et logs (`ci_watch_35.log`, `pip_audit_phase_b.log`, `pytest_phase_b.log`) exclus des modifications fonctionnelles ; ils restent non commités.

## 6. Résidus / points d'attention

- `GET /billing/fee-types` reste en `_finance` (consultation autorisée aux quatre rôles financiers), conforme à « consulter les finances ».
- La matrice backend repose sur les dépendances de route + le domaine ; le contrôle du tenant reste porté par `TenantContext` (inchangé, déjà audité).
- Prochaine sous-phase (3.2 — attribution des rôles) non commencée, conformément à la consigne.
