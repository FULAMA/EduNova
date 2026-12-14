# Phase 3.2.0 — Rapport d'inspection préalable : attribution sécurisée des rôles financiers

Branche : `fix/security-rbac-integrity-phase-3` @ `79d27c3`. Aucun fichier modifié à ce stade.

## 1. Mécanismes existants

### Routes (`src/presentation/api/routes/memberships.py`)
- `GET /memberships`, `POST /{id}/approve|suspend|reactivate|revoke`.
- Toutes protégées par `require_role("ADMIN", "DIRECTION")` ; tenant résolu côté serveur via `get_tenant_context` (jamais fourni par le client).
- Convention d'erreurs : `PermissionError → 403`, `LookupError → 404`, `ValueError → 400`.

### Use cases (`src/tenancy/application/use_cases/manage_membership_lifecycle.py`)
- `ListTenantMemberships`, `ChangeMembershipStatus` (approve/suspend/reactivate/revoke).
- `_get` applique le contrôle tenant **dans le use case** : `find_by_id(membership_id)` puis `membership.tenant_id != tenant_id → LookupError`. C'est le pattern à répliquer.
- Auto-lockout : suspend/revoke refusent `membership.user_id == actor_id`.

### Repository (`src/tenancy/infrastructure/repositories/sqlite_membership_repository.py`)
- `find_by_id` n'est PAS tenant-scopé (filtre par id seul) → le contrôle tenant doit rester explicite dans le use case (déjà le cas).
- `_save` : si `lifecycle_event is not None` → `UPDATE ... WHERE id = ? AND tenant_id = ?` (rowcount != 1 → LookupError) + `SQLiteLifecycleAuditRepository.save_event` dans la même connexion. Le chemin de mise à jour de rôle + audit existe donc déjà.

### Domaine (`src/tenancy/domain/entities/membership.py`)
- `Membership` figé (dataclass frozen), rôles canoniques via `MembershipRole` (normalisation TEACHER → PROF dans `parse`).
- Transitions de statut uniquement (`_transition` → `create_lifecycle_event` avec `allowed_roles`). **Aucune transition de changement de rôle n'existe** : à créer.

### Audit (`src/shared/domain/lifecycle.py`, `sqlite_lifecycle_audit_repository.py`)
- `create_lifecycle_event` valide `actor_role ∈ allowed_roles` (PermissionError) et le motif si obligatoire ; table `lifecycle_audit_events` (event_id, aggregate_type, aggregate_id, tenant_id, from_status, to_status, actor_id, actor_role, reason, occurred_at).

### Acteur autorisé côté serveur
- `get_active_membership_role` relit le rôle **en base** (`find_by_user_and_tenant`) — pas depuis le JWT. Un rôle périmé dans le token ne suffit pas.

## 2. Autres points d'entrée créant/modifiant des rôles (inventaire)

| Chemin | Rôle attribué | Risque |
|---|---|---|
| `register_establishment.py` | ADMIN au provisioning initial | Public mais crée un tenant + son ADMIN ; pas d'escalade. Hors périmètre. |
| Google login (`login_with_google.py`) | Aucun — lit le membership existant, rôle venu de la base | Aucun. |
| `select_tenant_context.py` | Aucun — lit le membership | Aucun. |
| Aucune invitation trouvée dans le code | — | — |

Conclusion : le nouvel endpoint sera le seul chemin de modification de rôle ; aucun doublon à neutraliser.

## 3. Risques identifiés et traitement prévu

| Risque | Traitement prévu |
|---|---|
| IDOR / cross-tenant | Contrôle `membership.tenant_id == tenant_id` dans le use case (pattern `_get` existant) + UPDATE SQL tenant-scopé (rowcount). |
| Élévation vers ADMIN/DIRECTION | Domaine : rôles cibles restreints à {ACCOUNTANT, CASHIER} — ValueError sinon. |
| Auto-attribution | Domaine : refus si `membership.user_id == actor_id`. |
| Contournement route | Contrôles dans le domaine + use case, pas seulement dans la route. |
| Rôle invalide / alias | `MembershipRole.parse` (normalisation TEACHER → PROF conservée) → ValueError → 400. |
| Modification sans trace | Événement d'audit obligatoire via `lifecycle_event` (l'UPDATE sans événement n'existe que pour l'INSERT initial). |

## 4. Plan d'implémentation (3.2.1)

1. **Domaine** — `Membership.assign_role(actor_id, actor_role, new_role, reason, occurred_at)` : refuse l'auto-attribution ; refuse les rôles cibles hors {ACCOUNTANT, CASHIER} ; conserve le statut ; crée l'événement d'audit avec `allowed_roles={ADMIN, DIRECTION}` et `from_status`/`to_status` portant les rôles (ex. `PROF → ACCOUNTANT`) pour tracer ancien et nouveau rôle.
2. **Use case** — `AssignMembershipRole.execute(tenant_id, membership_id, new_role, actor_id, actor_role, reason)` avec contrôle tenant explicite.
3. **DI** — `container.assign_membership_role()` + dépendance `get_assign_membership_role_use_case`.
4. **Schéma** — `MembershipRoleChangeRequest { role: str }`.
5. **Route** — `POST /memberships/{membership_id}/role`, `require_role("ADMIN","DIRECTION")`, erreurs mappées selon la convention.
6. Aucune migration nécessaire (colonne `role` TEXT déjà présente, UPDATE existant).

## 5. Tests prévus (3.2.2)

Fichier `tests/integration/test_membership_role_assignment_http.py` : les 12 cas exigés (ADMIN/DIRECTION × ACCOUNTANT/CASHIER autorisés ; ACCOUNTANT/CASHIER/PROF/PARENT/STUDENT → 403 ; cross-tenant refusé ; auto-attribution refusée ; cible ADMIN et DIRECTION refusées ; audit vérifié en base pour chaque modification autorisée ; aucun changement en cas de refus).

## 6. Conflits et non-régression

- Seul `test_fifty_decisions_lifecycles_http.py` touche `/memberships` (approve/suspend/reactivate/revoke) — non impacté (aucune modification des transitions existantes).
- Rôles non financiers : comportement inchangé (`assign_role` n'altère pas les transitions de statut).
- Tests : bases `:memory:` uniquement ; bases réelles intactes ; aucun commit.
