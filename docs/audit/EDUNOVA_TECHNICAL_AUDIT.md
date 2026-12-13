# Audit Technique Complet — EduNova (`FULAMA/EduNova`)

- **Branche consolidée** : `stabilization/audit-and-consolidation` (base `origin/main` @ `d0fc098`)
- **Branche locale historique préservée sans modification** : `main` @ `7de2882` + `wip/local-snapshot-2026-12-04` @ `cd6eaaa`
- **Périmètre analysé** : Backend Python 3.13 / FastAPI (`src/`, `tests/`, `tools/edunova/`) et Frontend React / Vite / TypeScript / Panda CSS (`frontend/`)

---

## 1. Architecture Globale et Clean Architecture / DDD

### 1.1 Organisation par Bounded Contexts (`src/`)
| Contexte | Responsabilité | Couches présentes |
|---|---|---|
| `src/identity/` | Authentification, MFA/TOTP, Google OAuth nonces, refresh tokens, liens élève/parent | `domain`, `application` |
| `src/tenancy/` | Établissements (`Tenant`), adhésions/rôles (`Membership`), provisioning | `domain`, `application`, `infrastructure` |
| `src/academic/` | Élèves, inscriptions (`Enrollment`), années, calendriers, périodes, classes, affectations, notes/relevés, délibérations, bulletins, contestations, risque & IA pédagogique | `domain`, `application` |
| `src/billing/` | Frais (`Charge`), catalogue (`FeeType`), affectations de frais, paiements idempotents, contre-écritures, reçus PDF, soldes multidevises | `domain`, `application`, `infrastructure` |
| `src/school/` | Fiche établissement multi-tenant (`SchoolProfile`) et validation stricte email | `domain`, `application` |
| `src/platform/` | Préparation socle plateforme (abonnements multi-établissements prévus ultérieurement) | `domain` |
| `src/integrations/` | Adaptateurs externes (Brevo, Courier, Firebase, Google Classroom/Calendar, Moodle, Jitsi, PostHog, Stripe/Flutterwave) et notifications | `domain`, `application`, `infrastructure` |
| `src/shared/` | Contexte tenant (`TenantContext`), contrat générique de cycle de vie (`LifecycleAuditEvent`, `create_lifecycle_event`) | `domain`, `application` |
| `src/infrastructure/` | Persistance SQLite (`SQLiteDatabase`, 51 migrations, dépôts `sqlite_*`), JWT (`JwtService`), sécurité, rendu PDF, service IA | transversale |
| `src/presentation/` | FastAPI (`create_app`), conteneur DI (`ApplicationContainer`), dépendances FastAPI (`auth.py`), 19 routeurs API, schémas Pydantic | présentation |

### 1.2 Conformité SOLID, Interfaces et Dépendances
- **Séparation Domain / Application / Infrastructure / Presentation** : Globalement respectée pour les contextes `identity`, `tenancy`, `academic`, `billing`, `school` et `integrations`. Les entités de domaine sont majoritairement des `@dataclass(frozen=True)` immuables (sauf `User`, `@dataclass` mutable dont les transitions produisent néanmoins de nouvelles instances via `dataclasses.replace`).
- **Conteneur d'injection de dépendances (`src/presentation/api/container.py`)** : Centralise l'instanciation des repositories et use cases et l'injection via `app.dependency_overrides` dans `create_app()`.
- **Anomalie corrigée (MyPy #1)** : `src/infrastructure/repositories/sqlite_enrollment_repository.py` importait un module inexistant `src.shared.infrastructure.repositories.sqlite_base_repository` et appelait `self._db.fetch_one/fetch_all/execute` inexistants sur `SQLiteDatabase`. Réécrit pour utiliser `SQLiteDatabase.connect()` et l'interface `EnrollmentRepository`.
- **Anomalie corrigée (Domain Entity bug)** : `Enrollment.transfer()` dans `src/academic/domain/entities/enrollment.py` appelait `UUID()` sans argument (`TypeError` à l'exécution) au lieu de `uuid4()`. Corrigé en `uuid4()`.
- **Cohérence Pydantic (`MyPy #2` & `MyPy #3`)** :
  - `src/presentation/api/routes/students.py` retournait des `dict` bruts dans `potential_duplicates` au lieu de `StudentDuplicateCandidateResponse`. Corrigé par construction explicite de `StudentCreatedResponse`.
  - `src/presentation/api/routes/ai_pedagogical.py` dépaquetait un `dict[str, str]` dans `ReportCardAIFeedbackResponse` (`**result`) en cassant le type `UUID`. Création de dataclasses typées dans `src/academic/application/dto/ai_pedagogical.py` (`ReportCardAIFeedback`, `EarlyWarningAIDiagnosis`, `ParentPortalAISummary`) et mapping explicite dans la route.

---

## 2. Audit des 15 Cycles de Vie Métier (PR #22 + Consolidation)

Audit exhaustif des entités, états autorisés, transitions, contrôle de rôle, traçabilité dans `lifecycle_audit_events` (migration `051`), et compatibilité historique :

| Entité | États autorisés | Transitions validées | Rôles autorisés (Domaine) | Persistance & Audit |
|---|---|---|---|---|
| `Tenant` | `PROVISIONING`, `ACTIVE`, `SUSPENDED`, `CLOSED` | `PROVISIONING -> ACTIVE`, `ACTIVE -> SUSPENDED\|CLOSED`, `SUSPENDED -> ACTIVE\|CLOSED`, `CLOSED -> {}` | `ADMIN` | `tenants.lifecycle_status` + `lifecycle_audit_events` |
| `User` | `PENDING`, `ACTIVE`, `SUSPENDED`, `DEACTIVATED` | `PENDING -> ACTIVE`, `ACTIVE -> SUSPENDED\|DEACTIVATED`, `SUSPENDED -> ACTIVE\|DEACTIVATED`, `DEACTIVATED -> {}` | `ADMIN` | `users.lifecycle_status` + `lifecycle_audit_events` |
| `Membership` | `PENDING`, `ACTIVE`, `SUSPENDED`, `REVOKED` | `PENDING -> ACTIVE`, `ACTIVE -> SUSPENDED\|REVOKED`, `SUSPENDED -> ACTIVE\|REVOKED`, `REVOKED -> {}` | `ADMIN`, `DIRECTION` (approbation) / `ADMIN` (suspension/révocation) | `memberships.lifecycle_status` + `lifecycle_audit_events` |
| `Student` | `ENROLLED`, `SUSPENDED`, `GRADUATED`, `WITHDRAWN` | `ENROLLED <-> SUSPENDED`, `ENROLLED\|SUSPENDED -> GRADUATED\|WITHDRAWN`, terminaux `{}` | `ADMIN`, `DIRECTION` | `students.lifecycle_status` + `lifecycle_audit_events` |
| `AcademicYear` | `DRAFT`, `ACTIVE`, `CLOSED` | `DRAFT -> ACTIVE` (unicité actif/tenant), `ACTIVE -> CLOSED` (vérifie clôture des périodes si `periods` fourni) | `ADMIN` (route HTTP) | `academic_years.status` (contrainte index unique actif) |
| `AcademicPeriod` | `DRAFT`, `ACTIVE`, `CLOSED` | `DRAFT -> ACTIVE -> CLOSED`, `CLOSED -> {}` | `ADMIN`, `DIRECTION` | `academic_periods.status` + `lifecycle_audit_events` |
| `StudentAssignment` | `DRAFT`, `ACTIVE`, `CLOSED`, `CANCELLED` | `DRAFT -> ACTIVE\|CANCELLED`, `ACTIVE -> CLOSED` | `ADMIN` (routes HTTP) | `student_assignments.status` + `closed_at` obligatoire si clôturé |
| `StudentAcademicRecord` | `DRAFT`, `VALIDATED` | `DRAFT -> VALIDATED` (verrouillage optimiste `version + 1`) | Route `ADMIN`/`DIRECTION` | `student_academic_records.status`, historique versé |
| `Deliberation` | `PREPARED`, `VALIDATED`, `ISSUED`, `REJECTED` | `PREPARED -> VALIDATED\|REJECTED`, `VALIDATED -> ISSUED`, `REJECTED -> {}`, `ISSUED -> {}` | `ADMIN`, `DIRECTION` | `academic_deliberations.lifecycle_status` + motif rejet + `report_card_id` |
| `ReportCard` | `DRAFT`, `ISSUED`, `SUPERSEDED` | `DRAFT -> ISSUED -> SUPERSEDED` (horodatage + signataire + `snapshot_hash`) | `ADMIN`, `DIRECTION` | `report_cards.status` + `lifecycle_audit_events` |
| `FeeType` | `DRAFT`, `ACTIVE`, `SUPERSEDED`, `INACTIVE` (alias legacy `PUBLISHED`/`ARCHIVED`) | `DRAFT -> ACTIVE`, `ACTIVE -> INACTIVE\|SUPERSEDED`, `INACTIVE -> ACTIVE` | `ADMIN`, `DIRECTION`, `ACCOUNTANT` | `billing_fee_types.lifecycle_status` + `lifecycle_audit_events` |
| `Charge` | `OPEN`, `PARTIALLY_PAID`, `SETTLED`, `CANCELLED`, `WRITTEN_OFF` | `OPEN -> PARTIALLY_PAID\|SETTLED` (paiement) / `CANCELLED\|WRITTEN_OFF` (clôture si `OPEN` sans paiement) | Paiement : `ADMIN`, `DIRECTION`, `ACCOUNTANT`, `CASHIER` ; clôture : `ADMIN`, `DIRECTION` | `billing_charges.lifecycle_status` + `lifecycle_audit_events` |
| `Payment` | `PENDING`, `CONFIRMED`, `CORRECTED`, `REJECTED` (reçu `ISSUED` \| `AMENDED`) | Paiement confirmé immuable en table, correction via contre-écriture `CounterEntry` (`CORRECTED` calculé/tracé) | `ADMIN`, `DIRECTION`, `ACCOUNTANT`, `CASHIER` | `billing_payments.lifecycle_status` + `billing_counter_entries` + `lifecycle_audit_events` |
| `IntegrationProvider` | `DISABLED`, `ENABLED`, `SUSPENDED`, `ERROR` | `DISABLED\|ERROR -> ENABLED` (paiements externes bloqués en V1), `ENABLED -> SUSPENDED\|ERROR`, `* -> DISABLED` | `ADMIN` (et `SYSTEM` pour `mark_error`) | Entité domaine prête (persistance V2 à compléter) |
| `Notification` | `PENDING`, `SENT`, `DELIVERED`, `FAILED`, `RETRYING` | `PENDING -> RETRYING\|SENT\|FAILED`, `RETRYING -> SENT\|FAILED`, `SENT -> DELIVERED\|FAILED` | `SYSTEM` uniquement | Entité domaine prête (`retry_count <= max_retries`) |

### Corrections critiques appliquées sur les cycles de vie (au-delà de PR #22)
1. **Confiance dans le rôle en base (routes API)** : PR #22 transmettait `current_user.role` aux use cases de transition dans `academic_records.py`, `academic_catalogues.py`, `billing.py` et `report_cards.py`. Remplacé par `actor_role: str = Depends(get_active_membership_role)` lisant `membership.role` depuis SQLite pour l'établissement actif.
2. **Cohérence `__post_init__` (`Tenant`, `User`, `Membership`, `Student`)** : Correction de `self.active and self.status.<flag>` vers `self.status.<flag>` (lorsque `status` est explicitement fourni) afin qu'un statut opérationnel ne soit pas silencieusement écrasé par une valeur `active=False` résiduelle, tout en maintenant la compatibilité descendante dans les repositories SQLite si une ligne legacy DB a `active = 0` (`is_active = 0`).
3. **Interaction trigger SQLite `048` / UPSERT `academic_periods`** : Correction de `SQLiteAcademicPeriodRepository.save()` (séparation explicite `INSERT` vs `UPDATE` au lieu de `INSERT ... ON CONFLICT DO UPDATE`, qui déclenchait à tort le trigger `BEFORE INSERT trg_academic_period_calendar_no_overlap_insert` lors de l'activation ou clôture d'une période).
4. **Câblage `ChangeAcademicYearStatus`** : Injection effective du `SQLiteAcademicPeriodRepository` dans `ApplicationContainer.change_academic_year_status()` (détecté et vérifié).

---

## 3. Registre des Anomalies par Criticité

| ID | Criticité | Composant / Fichier | Constat | État |
|---|---|---|---|---|
| `TECH-01` | **CRITIQUE** | `sqlite_enrollment_repository.py` | Import mort `sqlite_base_repository` + méthodes `SQLiteDatabase` inexistantes (échec MyPy #1) | **CORRIGÉ** (`0d0138e`) |
| `TECH-02` | **CRITIQUE** | `academic/domain/entities/enrollment.py` | `Enrollment.transfer()` appelait `UUID()` sans argument (`TypeError`) | **CORRIGÉ** (`a601a4d`) |
| `TECH-03` | **ÉLEVÉE** | `migration_047_enrollments_tenant_integrity.py` | FK `enrollments.academic_year_id -> academic_years(id)` non scopée tenant dans schéma legacy | **CORRIGÉ** (`0d0138e`) |
| `TECH-04` | **ÉLEVÉE** | `routes/students.py`, `routes/ai_pedagogical.py` | Typage incompatible MyPy (#2 et #3) et dict non typés entre use case et présentation | **CORRIGÉ** (`0d0138e`) |
| `TECH-05` | **ÉLEVÉE** | `frontend` sur `origin/main` | Imports cassés sur `origin/main` (`PageHeader`, `portals.css`, `StudentAccountPanel`) empêchant `npm run build` et 3 suites Vitest | **CORRIGÉ** (`3ea0435`) |
| `TECH-06` | **ÉLEVÉE** | `pip-audit` dans `.venv` | 65 vulnérabilités signalées dans 7 paquets de l'environnement local (`certifi`, `filelock`, `gitpython`, `pyasn1`, `pyjwt 2.13.0`, `pytest 7.4.3`, `setuptools`). Note : `pyproject.toml` demande déjà `PyJWT==2.15.0` et `pytest==9.0.3` mais le venv n'est pas resynchronisé | **OUVERT** (hors périmètre réseau/venv ; à resynchroniser en CI/prod) |
| `TECH-07` | **MOYENNE** | Dépôt Git local (`main`, WIP, `src/features/`) | Fichiers `.tsx`/`.css` frontend dupliqués dans l'arbre Python (`src/features/dashboard/...`) ; branche locale `main` divergente de `origin/main` avec fonctionnalités 8-10 inachevées | **CORRIGÉ / ISOLÉ** (`a601a4d`, `wip/local-snapshot-2026-12-04`) |
| `TECH-08` | **MOYENNE** | `integrations/infrastructure/services/flutterwave_payment_gateway.py` | Stub de passerelle affichant sur stdout ; désactivé en V1 par `IntegrationProvider.enable()` mais à ne jamais exposer sans implémentation HMAC/TLS réelle | **ATTÉNUÉ** (documenté, non câblé) |
| `TECH-09` | **FAIBLE** | Tests `pip-audit` CI | `continue-on-error: true` dans `.github/workflows/edunova-ci.yml` masque les CVE dépendances en CI | **À DURCIR** après mise à jour des dépendances |
| `TECH-10` | **FAIBLE** | Dépôt `.venv` / dossiers locaux | Dossier nested `EduNova/` untracked et DB de test/run (`edunova_test.db`, `tmp_db/`) hors suivi Git (`.gitignore`) | **ISOLÉ** (non modifié) |

---

## 4. Mise à jour 2025-12-09 — Stabilisation PHASE B (`feat/stabilization-phase-b`, commit `b8c907a`)

Corrections appliquées par-dessus l'état décrit ci-dessus (aucune désactivation de test, aucun masquage de configuration) :

1. **MyPy F811** : doublon `transfer_atomically` dans `src/academic/application/interfaces/enrollment_repository.py` — la première déclaration abstraite (docstring courte) a été supprimée ; le contrat documenté unique (atomicité exigée des implémentations, `NotImplementedError` par défaut) est conservé.
2. **Ruff** : imports locaux redondants supprimés dans `record_class_attendance.py` (les imports top-level deviennent utilisés) ; imports inutilisés supprimés dans `attendance.py`, `parent_portal.py` ; variables inutilisées supprimées dans `tests/integration/test_attendance_bulk_http.py` et `test_student_import_http.py`.
3. **Bandit B608** : `list_published_for_audiences` réécrite en SQL 100 % statique — 4 emplacements `?` fixes (un par valeur de `AnnouncementAudience`), slots inutilisés remplis par sentinelle vide, garde-fou `RuntimeError` si l'enum change. Aucune construction dynamique de SQL.

Résultats après corrections : compileall OK · MyPy **0 erreur** (561 fichiers) · Ruff **0 erreur** (`src` + `tests`) · Bandit **0 alerte** moyenne+ · pip-audit **aucune vulnérabilité** · **pytest 1569 passés** (288 s).

---

## 5. Mise à jour — Idempotence de la préparation de délibération (`fix/deliberation-idempotence`)

**Anomalie découverte lors de la validation de bout en bout des portails (peuplement de démonstration).** Deux appels consécutifs à `GET /academic-records/{student_id}/{academic_period_id}/deliberation` produisaient une erreur 500 : `sqlite3.IntegrityError: UNIQUE constraint failed: academic_deliberations.tenant_id, academic_deliberations.student_id, academic_deliberations.academic_period_id, academic_deliberations.record_version, academic_deliberations.version`. La contrainte UNIQUE impose qu'une délibération soit unique par (établissement, élève, période, version du dossier, version) ; le use case `PrepareDeliberation` créait systématiquement une nouvelle ligne au lieu de retourner la délibération existante.

**Correction appliquée à la couche applicative** (règle métier, pas contournement) :

1. `src/academic/application/use_cases/prepare_deliberation.py` : avant création, recherche d'une délibération existante pour la même version du dossier validé. Si elle existe en `PREPARED`/`VALIDATED`/`ISSUED`, elle est retournée telle quelle (la décision est déterministe pour une version de dossier donnée) ; si elle est `REJECTED`, un `ValueError` explicite est levé (corriger le dossier pour produire une nouvelle version). Une modification du dossier (nouvelle version) crée bien une nouvelle délibération.
2. `src/academic/application/interfaces/deliberation_repository.py` : nouvelle méthode `find_for_record(tenant_id, student_id, academic_period_id, record_version)` avec implémentation par défaut `None` (les fakes existants restent valides).
3. `src/infrastructure/repositories/sqlite_deliberation_repository.py` : implémentation SQLite de `find_for_record` (requête statique paramétrée, `ORDER BY version DESC LIMIT 1`).
4. `tests/unit/academic/application/use_cases/test_prepare_deliberation.py` : 3 nouveaux tests — idempotence (2 exécutions → 1 seule sauvegarde, même identifiant), nouvelle délibération après changement de version du dossier, refus explicite d'une délibération rejetée.

**Vérification en conditions réelles** : double `execute()` sur `ApplicationContainer(database_path=":memory:")` (migrations complètes) → le second appel retourne la délibération existante (`IDEMPOTENT: True`) au lieu du 500. Résultats : compileall OK · MyPy **0 erreur** (472 fichiers `src`) · Ruff **0 erreur** · Bandit **0 alerte** · pytest **119 passés** (tests unitaires academic + intégration relevés/HTTP).
