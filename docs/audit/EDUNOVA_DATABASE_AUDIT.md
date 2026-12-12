# Audit Base de Données et Migrations SQLite — EduNova (`FULAMA/EduNova`)

- **Moteur / Runner** : `SQLiteDatabase` (`src/infrastructure/persistence/database.py`) + `MigrationRunner` (`src/infrastructure/persistence/migrations/runner.py`)
- **Exécution transactionnelle** : Chaque migration s'exécute dans un `SAVEPOINT`, triée par numéro de version unique (`ValueError` si doublon), avec journalisation dans `schema_migrations`.
- **Nombre total de migrations sur `stabilization/audit-and-consolidation`** : **51 migrations** (`001` à `051`).

---

## 1. Protection des Bases Personnelles Existantes

Conformément aux règles strictes d'intervention :
- `edunova.db` et `edunova_dev.db` **n'ont jamais été modifiées, ouvertes en écriture ni supprimées**.
- État constaté initialement et maintenu intact : `schema_migrations` à la version **`046`** sur `edunova.db` et `edunova_dev.db`.
- D'autres bases annexes présentes localement (non suivies par Git : `edunova_test.db` à `055`, `tmp_db/audit_import_check.db` à `049`, `run_data/edunova.db` et `tmp_db/edunova_dev.db` à `038`) n'ont pas été altérées.
- Tous les tests d'application de migrations et de non-régression ont été exécutés sur SQLite `:memory:` ou sur une copie temporaire isolée dans `tempfile.TemporaryDirectory()`.

---

## 2. Inventaire Complet des Migrations (`001` – `051`)

| Plage | Contenu principal | Provenance |
|---|---|---|
| `001` – `016` | Socle initial, cloisonnement `tenant_id` multi-tables, intégrité composite (`008`, `011`), `memberships` (`013`), versionnement/statut/clé composite `student_academic_records` (`014`–`016`) | `origin/main` |
| `017` – `023` | Catalogues académiques (`017`), identités externes (`018`), historique dossiers (`019`), années & affectations élèves (`020`–`021`), présences (`022`–`023`) | `origin/main` |
| `024` – `027` | Socle facturation (`024`), corrections (`025`), catalogue frais (`026`), affectations frais (`027`) | `origin/main` |
| `028` – `031` | Délibérations (`028`–`029`), liens compte élève (`030`), bulletins (`031`) | `origin/main` |
| `032` – `038` | Snapshots & applicabilité des frais (`032`–`034`), intégrité contre-passation/reçus/immutabilité paiements (`035`–`038`) | `origin/main` |
| `039` – `046` | Sécurité jetons consommés (`039`), anti-rejeu TOTP (`040`), rappels frais (`041`), contestations de notes (`042`), matricule élève (`043`), liens parent-élève (`044`), affectations enseignants (`045`), nonces Google Auth (`046`) | `origin/main` |
| **`047`** | `migration_047_enrollments_tenant_integrity.py` : Reconstruction de `enrollments` pour remplacer les FK simples non scopées tenant par des FK composites `(tenant_id, student_id)`, `(tenant_id, academic_year_id)`, `(tenant_id, academic_class_id)` + `UNIQUE (tenant_id, id)` + `UNIQUE (tenant_id, student_id, academic_year_id)` | **Stabilisation (`0d0138e`)** |
| **`048`** | `migration_048_academic_calendars.py` *(renumérotée depuis `039` de PR #16)* : Table `academic_calendars`, colonne nullable `academic_periods.academic_calendar_id`, 4 triggers d'appartenance tenant et de non-chevauchement par calendrier | **PR #16 (`aa1cd1a`)** |
| **`049`** | `migration_049_school_profiles.py` *(renumérotée depuis `040` de PR #18)* : Table `school_profiles` (clé primaire `tenant_id`, FK `tenants(id)`, trigger `updated_at`) | **PR #18 (`aa1cd1a`)** |
| **`050`** | `migration_050_school_profile_audit.py` *(renumérotée depuis `041` de PR #18)* : Table append-only `school_profile_audit` + triggers d'immutabilité `no_update` / `no_delete` | **PR #18 (`aa1cd1a`)** |
| **`051`** | `migration_051_lifecycle_contracts.py` *(renumérotée depuis `047` de PR #22)* : Colonnes `lifecycle_status` / `status` avec `CHECK` sur `users`, `memberships`, `tenants`, `students`, `academic_periods`, `academic_deliberations`, `billing_charges`, `billing_payments`, `billing_fee_types`, backfill des données existantes, réinstallation sûre de `trg_billing_payments_no_update` après `ALTER`, et création de la table immuable `lifecycle_audit_events` | **PR #22 (`f0111d9`)** |

---

## 3. Contrôle Spécifique de la Migration `047` et de `051`

### 3.1 Anomalie résolue sur la table `enrollments` (Migration `047`)
- Sur `origin/main`, la migration `047` n'existait pas et la table `enrollments` conservait une FK `academic_year_id -> academic_years(id)` sans portée `tenant_id`, créant l'unique écart d'intégrité tenant détecté lors de l'audit du schéma SQLite.
- La migration `047` recrée `enrollments` sous contrainte stricte composite `(tenant_id, ...)` tout en préservant l'ensemble des enregistrements existants.

### 3.2 Renumérotation sans collision et Interaction Trigger `048` / `051`
- Sur `origin/main`, les versions `039` à `046` étaient déjà occupées : les migrations des PR #16 (`039`), #18 (`040`, `041`) et #22 (`047`) entraient directement en collision avec `MigrationRunner` (rejet par `ValueError` pour version dupliquée). Elles ont été proprement déplacées en **`048`, `049`, `050`, `051`**.
- **Anomalie corrigée en intégration (`048` + `051`)** : `SQLiteAcademicPeriodRepository.save()` (PR #22) utilisait `INSERT INTO academic_periods ... ON CONFLICT DO UPDATE`. Sous SQLite, les triggers `BEFORE INSERT` s'exécutent *avant* la résolution `ON CONFLICT` : le trigger `trg_academic_period_calendar_no_overlap_insert` (ajouté par `048`) bloquait donc toute transition (`activate`/`close`) sur une période existante. Corrigé dans `SQLiteAcademicPeriodRepository.save()` en exécutant `INSERT` ou `UPDATE` explicitement.
- **Note sur `billing_charges` dans la migration `051`** : le backfill utilise `SUM(CAST(... AS DECIMAL))` à la migration ponctuelle ; il reste recommandé sur les futures migrations d'éviter `CAST(... AS DECIMAL)` SQLite (flottant IEEE-754 interne) pour des montants critiques si un arrondi exact en centimes est requis.

### 3.3 Vérification sur Copie Temporaire de Base Historique (`edunova.db`)
- Un essai d'upgrade a été exécuté sur une copie temporaire isolée de `edunova.db` (passant de la version **`046`** à **`051`**, soit les 51 migrations appliquées).
- **Résultat observé** : passage `046 -> 051` réussi sans perte de données et `PRAGMA foreign_key_check` = **`0` erreur**.

---

## 4. Mise à jour 2025-12-09 — Contrôle PHASE C (`feat/stabilization-phase-b`)

Contrôle exécuté sur une base SQLite **temporaire isolée** (`tempfile`, supprimée après contrôle) ; `edunova.db` et `edunova_dev.db` n'ont pas été touchées.

| Contrôle | Résultat |
|---|---|
| Migrations appliquées sur base vide | **55 / 55** (`001` → `055`), chaîne complète sans erreur |
| Continuité des versions (`001`..`055` sans trou) | OK |
| Dernière version | `055` — `migration_055_communications.py` (annonces) |
| `PRAGMA integrity_check` | `ok` |
| `PRAGMA foreign_key_check` | **0 violation** (45 tables) |
| Idempotence (second passage complet du `MigrationRunner`) | OK — aucun changement de `schema_migrations` |
| Index sondés | `announcements` (2), `attendance_records` (3), `students` (4), `schema_migrations` (1) |

Nouvelles migrations depuis l'audit précédent (51) :

| Version | Contenu | Provenance |
|---|---|---|
| `052` | `migration_052_teacher_assignment_lifecycle.py` — cycle de vie affectations enseignants | Travaux post-consolidation `main` |
| `053` | `migration_053_enrollments_active_index.py` — index inscriptions actives | Travaux post-consolidation `main` |
| `054` | `migration_054_enrollment_internal_transfer.py` — transferts internes atomiques | Travaux post-consolidation `main` |
| `055` | `migration_055_communications.py` — table `announcements` (audiences, statuts DRAFT/PUBLISHED/ARCHIVED) | DM communications (`466b7d4`) |
