# Phase 3.2 — Attribution sécurisée des rôles financiers — Rapport

Branche : `fix/security-rbac-integrity-phase-3` @ `79d27c3`. Statut : TERMINÉE — en attente de validation explicite avant Phase 3.3. Aucun commit effectué.

## 1. Fichiers modifiés

| Fichier | Modification |
|---|---|
| `src/tenancy/domain/entities/membership.py` | Nouvelle méthode `assign_role(actor_id, actor_role, new_role, reason)` : refuse l'auto-attribution, refuse les cibles hors {ACCOUNTANT, CASHIER} (`MembershipRole.parse` conserve TEACHER → PROF), crée un événement d'audit `allowed_roles={ADMIN, DIRECTION}` avec `from_status=ROLE:<ancien>` / `to_status=ROLE:<nouveau>`. Le statut du membership est inchangé. |
| `src/tenancy/application/use_cases/manage_membership_lifecycle.py` | Nouveau use case `AssignMembershipRole` : contrôle tenant explicite `membership.tenant_id != tenant_id → LookupError` (pattern `_get` existant), puis délégation au domaine, puis `save`. |
| `src/presentation/api/container.py` | Wiring `assign_membership_role()` → `AssignMembershipRole(self._membership_repository())`. |
| `src/presentation/api/dependencies/__init__.py` | Dépendance `get_assign_membership_role_use_case`. |
| `src/presentation/api/app.py` | `dependency_overrides[get_assign_membership_role_use_case]` (voir §3, incident maîtrisé). |
| `src/presentation/api/schemas/membership.py` | `MembershipRoleChangeRequest { role: str, reason: str | None }`. |
| `src/presentation/api/routes/memberships.py` | `POST /memberships/{membership_id}/role` avec `require_role("ADMIN", "DIRECTION")`, tenant serveur via `get_tenant_context`, rôle acteur relu en base via `get_active_membership_role`, erreurs mappées PermissionError→403 / LookupError→404 / ValueError→400. |
| `tests/integration/test_membership_role_assignment_http.py` | Nouveau : 9 tests couvrant les 13 cas exigés (voir §4). |
| `docs/audits/phase-3-2-0-inspection.md` | Rapport d'inspection préalable (produit avant toute modification). |

Aucune migration créée (non requise : colonne `role` TEXT existante, chemin UPDATE + audit déjà présent dans le repository).

## 2. Règles de sécurité implémentées (défense en profondeur)

1. **Route** : `require_role("ADMIN", "DIRECTION")` — 403 avant le handler pour tout autre rôle.
2. **Rôle acteur** : relu en base (`get_active_membership_role` → `find_by_user_and_tenant`), jamais pris dans le JWT.
3. **Tenant** : résolu côté serveur (`get_tenant_context`) ; le use case refuse `membership.tenant_id != tenant_id` ; le repository `save` met à jour avec `WHERE id = ? AND tenant_id = ?` (rowcount != 1 → LookupError).
4. **Domaine** : auto-attribution refusée ; cibles limitées à ACCOUNTANT/CASHIER ; acteur limité à ADMIN/DIRECTION via `create_lifecycle_event` (indépendant de la route).
5. **Audit** : chaque modification autorisée insère une ligne dans `lifecycle_audit_events` (acteur, rôle acteur, ancien rôle, nouveau rôle, tenant, horodatage) dans la même connexion que l'UPDATE.
6. Un appel API direct sans passer par la route est bloqué au niveau domaine et use case ; les contrôles ne résident pas uniquement dans le contrôleur.

## 3. Incident maîtrisé pendant l'implémentation (transparence)

Première exécution : les attributions légitimes renvoyaient 404. Cause : `create_app` n'installe `dependency_overrides` que pour une liste fixe de dépendances ; `get_assign_membership_role_use_case` n'y figurait pas et retombait sur le conteneur global (`ApplicationContainer()` par défaut → chemin `edunova.db`). Conséquence analysée : **lecture seule** sur `edunova.db` (SELECT puis LookupError avant tout `save`) — vérifié : `mtime` de `edunova.db` inchangé (2026-12-11 23:19), taille inchangée (684 032 octets). Correction : ajout de l'override à côté des use cases memberships existants (`app.py:499`). Toutes les exécutions ultérieures utilisent les conteneurs `:memory:` des tests.

## 4. Résultats réels des tests

| Commande | Résultat |
|---|---|
| `.venv/Scripts/python.exe -m pytest tests/integration/test_membership_role_assignment_http.py -v` | **9 passed** |
| `.venv/Scripts/python.exe -m pytest tests/integration/test_fifty_decisions_lifecycles_http.py tests/integration/test_authorization_http.py tests/integration/test_membership_role_assignment_http.py tests/integration/test_billing_rbac_http.py tests/unit/tenancy -q` | **54 passed, 0 failed** |
| `.venv/Scripts/python.exe -m ruff check` (fichiers modifiés) | 0 erreur |
| `.venv/Scripts/python.exe -m mypy` (membership.py, manage_membership_lifecycle.py, routes/memberships.py) | Success: no issues in 3 files |

Couverture par rapport aux cas exigés :
- ADMIN → ACCOUNTANT : autorisé, rôle persisté, événement d'audit vérifié en base (`ROLE:PROF → ROLE:ACCOUNTANT`, actor_role=ADMIN).
- ADMIN → CASHIER, DIRECTION → ACCOUNTANT, DIRECTION → CASHIER : autorisés (4 tests).
- ACCOUNTANT, CASHIER, PROF, PARENT, STUDENT tentent une attribution : 403, rôle inchangé, **aucun événement d'audit**.
- Cross-tenant (ADMIN tenant A → membership tenant B) : 404, rôle inchangé, aucun audit.
- Auto-attribution : 400 (refus domaine), rôle inchangé.
- Cibles ADMIN, DIRECTION, prof (minuscule), TEACHER (alias) : 400, rôle inchangé, aucun audit.
- Membership inexistant : 404.

## 5. Preuves d'isolation multi-tenant

- `test_cross_tenant_modification_is_rejected` : membership d'un autre tenant → 404 (`LookupError("Membership introuvable dans cet etablissement.")`), état cible vérifié inchangé en base, aucune trace d'audit.
- L'UPDATE repository est doublement scopé (id + tenant_id) : même une régression du contrôle use case laisserait l'UPDATE sans effet (rowcount 0 → LookupError).
- Le tenant provient exclusivement du JWT validé + relecture en base ; aucun `tenant_id` accepté du client.

## 6. Limites restantes

- Le changement de rôle est permis quel que soit le statut du membership cible (PENDING/SUSPENDED/REVOKED), conformément au comportement des transitions existantes (aucune restriction d'état n'existait) ; l'accès effectif reste gouverné par le statut. Une restriction éventuelle (ex. refuser sur REVOKED) est une décision métier à prendre.
- La contrainte CHECK en base sur `memberships.role` reste planifiée en Phase 3.4.
- `find_by_id` reste non scopé par design (contrôle explicite dans les use cases) ; un filtrage SQL supplémentaire pourrait être envisagé en durcissement global, hors périmètre de cette sous-phase.

## 7. Protections respectées

- `edunova.db` (mtime 2026-12-11, 684 032 o), `edunova_test.db` (2026-12-13, 729 088 o) : intacts — vérifié après chaque étape. Tests exclusivement sur `:memory:`.
- Aucun commit, push, merge, rebase, reset, clean ; `main` et les branches distantes inchangées ; aucune PR modifiée.
- Artefacts `frontend/styled-system/*` et logs exclus des modifications fonctionnelles.
- Les serveurs de dév lancés à votre demande tournent toujours sur `edunova_runtime.db` (base dédiée).
