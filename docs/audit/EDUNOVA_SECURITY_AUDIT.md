# Audit de Sécurité et Multi-Tenancy — EduNova (`FULAMA/EduNova`)

- **Cible auditée** : API FastAPI (`src/presentation/api/`), sécurité (`src/infrastructure/security/`), accès SQLite, frontend client et dépendances Python.
- **Scanners exécutés** : `bandit -r src -ll` (0 issue Medium/High, 0 `#nosec`), `mypy --explicit-package-bases`, `ruff check`, `pip-audit`, et tests d'intégration HTTP négatifs multi-tenants.

---

## 1. Authentification, Sessions, JWT et MFA

| Mécanisme | Implémentation observée | État |
|---|---|---|
| Signature JWT | `PyJWT` (`HS256`) dans `src/infrastructure/security/jwt_service.py` avec expiration configurable et validation de longueur minimale (`_MINIMUM_JWT_SECRET_LENGTH = 32`) + liste noire `_FORBIDDEN_JWT_SECRETS` en staging/production | **CONFORME** (hérité et vérifié) |
| Refresh Tokens & Rotation | `SQLiteRefreshTokenRepository`, identifiant `jti` et révocation/consommation atomique (`migration_039_consumed_tokens.py`) | **CONFORME** |
| MFA / TOTP | Vérification TOTP avec fenêtre limitée et anti-rejeu persistant (`migration_040_totp_anti_replay.py`) | **CONFORME** |
| Enrôlement / Vérification 2FA | `/auth/2fa/setup/{user_id}` et `/auth/2fa/verify/{user_id}` vérifiaient l'authentification sans contrainte propriétaire stricte ni blocage de ré-enrôlement | **CORRIGÉ** (`a601a4d` : strictement limité à `current_user.id == user_id` et refus si `user.two_factor_enabled` déjà actif) |
| Google Identity Auth | Vérification via `google-auth` + anti-rejeu de nonce persistant (`migration_046_google_auth_nonces.py`) | **CONFORME** |
| Hashage mots de passe & Anti brute-force | `Argon2`/`Passlib` ou PBKDF2 dédié selon service + limiteur double `(IP)` et `(IP, email)` dans `auth.py` | **CONFORME** |

---

## 2. Multi-Tenancy, RBAC et Protection IDOR

### 2.1 Règle d'or de confiance côté serveur
- Les autorisations d'accès HTTP s'appuient sur `require_role(...)`, `require_finance_role()`, `require_finance_manager_role()` et `get_active_membership_role` dans `src/presentation/api/dependencies/auth.py`.
- Le rôle est **relu à chaque requête depuis la table `memberships` pour `(current_user.id, tenant_context.tenant_id)`** (jamais depuis une déclaration client non vérifiée, ni depuis un rôle global potentiellement obsolète sur `users.role`).

### 2.2 Failles IDOR / RBAC détectées et corrigées
1. **`grade_disputes.py` (`POST /academic/disputes`, `GET /academic/disputes`)** :
   - Avant consolidation : tout utilisateur du tenant (y compris `CASHIER`) pouvait créer ou lister des contestations de notes sans restriction d'appartenance à l'élève ou de rôle autorisé.
   - Correctif (`a601a4d`) : restriction explicite par rôle métier actif (`membership.role` via `get_active_membership_role`) :
     - `STUDENT` : accès exclusivement à son propre `student_id` vérifié via `student_user_links` (`get_student_user_link_repository`).
     - `PARENT` : accès exclusivement à ses enfants liés dans `parent_student_links`.
     - Staff (`ADMIN`, `DIRECTION`, `TEACHER`, `PROF`) : autorisé dans le tenant.
     - Tout autre rôle (ex. `CASHIER`, `ACCOUNTANT`) : HTTP `403`.
     - Bug annexe corrigé : le paramètre `status` de `list_disputes` écrasait `fastapi.status`, provoquant des erreurs internes ; renommé en `status_filter = Query(None, alias="status")`.
2. **Transitions DDD de PR #22 (`academic_catalogues.py`, `academic_records.py`, `billing.py`, `report_cards.py`)** :
   - PR #22 transmettait `current_user.role` (rôle global du token/user) aux méthodes de transition du domaine au lieu du rôle de l'adhésion dans l'établissement actif.
   - Correctif (`f0111d9`) : injection de `actor_role: str = Depends(get_active_membership_role)`.
3. **Portée d'isolation facturation & fiche établissement** :
   - Ajout de `test_billing_data_is_isolated_between_two_tenants` (vérifie 404 inter-tenant sur summary, receipt PDF, paiement sur `charge_id` d'un autre tenant, correction de paiement inter-tenant).
   - Ajout de tests d'isolation `school_profile` et `academic_calendars` (vérifiés par clés étrangères composites `(tenant_id, ...)` et triggers SQLite).

---

## 3. Sécurité Applicative, Injection SQL, CORS et En-têtes HTTP

| Point de contrôle | Constat initial | Action réalisée | Résultat Bandit / Tests |
|---|---|---|---|
| SQL dynamique (`B608`) dans `src/billing/infrastructure/sqlite_repository.py` | `list_payments` et `list_arrears` utilisaient des `f"""... WHERE {where_clause}"""` (4 alertes Bandit Medium) | Réécriture en requêtes SQL statiques entièrement paramétrées avec prédicats `(? IS NULL OR ...)` | `0` alerte Bandit (`0d0138e`, conservé dans `f0111d9`) |
| SQL dynamique (`B608`) dans `src/infrastructure/repositories/sqlite_grade_dispute_repository.py` | `list()` utilisait `f"""... WHERE {' AND '.join(clauses)}"""` (1 alerte Bandit Medium) | Réécriture en requête SQL statique paramétrée | `0` alerte Bandit (`0d0138e`) |
| Appel HTTPS + fuite d'URL (`B310`) dans `src/infrastructure/ai/pedagogical_ai_service.py` | `urllib.request.urlopen` sur URL incluant `?key=...` en query string | Remplacement par `http.client.HTTPSConnection("generativelanguage.googleapis.com", timeout=5)` et passage de la clé via l'en-tête `x-goog-api-key` | `0` alerte Bandit (`0d0138e`) |
| Regex CORS `http://127\.0\.0\.1:\d+` | Active même hors dev/test dans `create_app` | Restreinte à `environment in {"development", "test"}` (`None` en staging/production) | Vérifié par `test_api_security_hardening.py` |
| En-têtes HTTP de sécurité | Absence de `Content-Security-Policy` et `Cache-Control: no-store` sur réponses API non-HTML | Ajout de `CSP: default-src 'none'; frame-ancestors 'none'` et `Cache-Control: no-store` dans le middleware de `src/presentation/api/app.py` | Vérifié par `test_api_security_hardening.py` |
| Masquage de failles | Vérification que `# nosec` n'est utilisé nulle part | Scan Bandit confirmé : `Total lines skipped (#nosec): 0` | `0` suppression de règle |

---

## 4. Vulnérabilités de Dépendances (`pip-audit`)

Exécution observée dans `.venv` (`pip-audit --progress-spinner off`, code retour `1` — **65 vulnérabilités connues dans 7 paquets**, plus package local `edunova 0.1.0` ignoré car non publié sur PyPI) :

| Paquet installé (`.venv`) | Version installée | Exigence `pyproject.toml` | Versions correctives signalées | Remarque |
|---|---|---|---|---|
| `pyjwt` | `2.13.0` | `PyJWT==2.15.0` | `2.14.0` / `2.15.0` | Le `.venv` local est en retard sur `pyproject.toml` (15 CVEs signalées dont `PYSEC-2026-4141`, `PYSEC-2026-4183`) |
| `pytest` | `7.4.3` | `pytest==9.0.3` | `9.0.3` | Idem (`PYSEC-2026-1845` ; dev-only) |
| `certifi` | `2026.7.22` | Transitive | `2026.10.18` | `PYSEC-2026-4320` |
| `filelock` | `4.0.12` | Transitive | `4.2.1` / `4.2.12` / `4.3.0` | Vulnérabilités TOCTOU/traversal |
| `gitpython` | `3.2.0` | Transitive (outil dev) | `3.2.1` | `CVE-2026-114145` |
| `pyasn1` | `0.6.4` | Transitive (`google-auth`) | `0.6.5` | 4 CVEs |
| `setuptools` | `84.0.0` | Environnement build | `84.1.0` | `GHSA-xmj3-9gf7-h52w` |

**Action requise avant mise en production / CI stricte** : reconstruire/synchroniser les environnements Python depuis `pyproject.toml` avec des versions minimales épinglées pour `certifi>=2026.10.18`, `filelock>=4.3.0`, `pyasn1>=0.6.5`, puis retirer `continue-on-error: true` sur `pip-audit` dans `.github/workflows/edunova-ci.yml`.

---

## 5. Mise à jour 2025-12-09 — Contrôle PHASE C (`feat/stabilization-phase-b`)

| Contrôle | Résultat |
|---|---|
| Tests sécurité + autorisation + auth (hardening, authorization, logout, me, self-service) + tests unitaires | **1192 passés, 0 échec** (104 s) |
| Bandit (`-r src -ll`) | **0 alerte** moyenne+ après correction B608 (`sqlite_announcement_repository.py` — requête rendue 100 % statique, slots `?` fixes, sentinelle vide, garde-fou si l'enum d'audience évolue) |
| pip-audit | **Aucune vulnérabilité connue** (seul le paquet local `edunova 0.1.0` non auditable sur PyPI, attendu) |
| JWT | HS256, accès 15 min, refresh 7 j, jetons consommés révocables (migration `039`), rejet secret < 32 caractères |
| Hachage | Argon2 (`argon2_password_hasher.py`) |
| 2FA | TOTP via `pyotp` + anti-rejeu (migration `040`) |
| Rate limiting | `InMemoryRateLimiter` câblé dans `container.py` / `app.py` — **risque résiduel documenté** : état en mémoire, non persistant ni partagé multi-processus ; à remplacer par un backend persistant avant tout déploiement multi-instances |
