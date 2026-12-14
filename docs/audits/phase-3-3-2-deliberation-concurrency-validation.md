# Phase 3.3.2 — Validation approfondie de la concurrence des délibérations

Statut : validation exécutée, en attente de revue avant Phase 3.4.
Branche : `fix/security-rbac-integrity-phase-3` @ `79d27c3` (aucun commit créé).

## 1. État initial du dépôt

Vérifié avant toute exécution :

```
git branch --show-current → fix/security-rbac-integrity-phase-3
git rev-parse --short HEAD → 79d27c3
git stash list → vide
```

Modifications locales préexistantes (Phases 3.1, 3.2, 3.3.1) intactes avant et après les tests. Aucune opération Git destructive (`reset`, `clean`, `restore`, `checkout`, `stash`) exécutée.

## 2. Inspection du code existant

Fichiers examinés en lecture seule, sans modification :

| Fichier | Points relevés |
|---|---|
| `sqlite_deliberation_repository.py` | `save()` : boucle bornée 3 tentatives, délais 0,05 s/0,1 s ; `_is_expected_unique_conflict` (SQLITE_CONSTRAINT + `UNIQUE constraint failed` + `academic_deliberations.`) ; `_is_transient_lock` (SQLITE_BUSY/LOCKED) ; `_find_conflicting_existing` avec garde `record_version is None` et concordance des 4 champs métier. Conforme au rapport 3.3.1. |
| `sqlite_deliberation_repository.py` (validate/reject) | `BEGIN IMMEDIATE` + relecture + garde `rowcount != 1` sur `version` attendue + événement d'audit écrit dans la même transaction. La garde d'entité (`ValueError` si statut != PREPARED) s'applique AVANT l'UPDATE. |
| `database.py` | `PRAGMA busy_timeout = 5000` présent dans les deux branches de `connect()` (lignes 24 et 35) ; `foreign_keys = ON` ; journal `delete` (pas de WAL). Chaque appel ouvre une nouvelle connexion pour les bases fichier. |
| `prepare_deliberation.py` | Idempotence amont : `find_for_record` avant création ; REJECTED sur la même version → `ValueError` ; sinon `save()` (délègue l'idempotence SQL au repository). `record_version = record.version`. |
| `validate_deliberation.py` / `reject_deliberation.py` | Délégation au repository (non modifiés). |
| `academic_records.py` (routes) | Mapping erreurs : `DeliberationConcurrencyError` → 409 ; `ValueError` → 404 (« introuvable ») ou 400 (lignes 247-255, 300-309). Aucun 500 possible pour les refus de course. |
| Migration 028 | `UNIQUE (tenant_id, student_id, academic_period_id, record_version, version)` intacte (non modifiée). |
| Migration 029 | Colonnes `validated_by`/`validated_at` (idempotente). |
| Migration 051 | `lifecycle_status` CHECK IN ('PREPARED','VALIDATED','ISSUED','REJECTED') + colonnes `rejected_*` sur `academic_deliberations`. |
| Tests 3.3.1 | `test_deliberation_save_idempotency.py` : 11 tests, inchangés, toujours verts. |
| Audit | `SQLiteLifecycleAuditRepository.save_event` écrit dans `lifecycle_audit_events` dans la transaction de la transition ; seule une transition (validate/reject) émet un événement, la création PREPARED n'en émet pas. |

**Cohérence avec le rapport 3.3.1 : confirmée** — le code réel correspond aux descriptions de lignes et aux comportements annoncés.

## 3. Architecture des tests multi-processus

Fichier créé : `tests/integration/test_deliberation_concurrency_multiprocess.py` (seul fichier ajouté par cette phase ; aucun fichier fonctionnel modifié).

- **Processus** : `multiprocessing.get_context("spawn")` — deux processus OS réellement indépendants, chacun ouvrant sa propre pile de connexions SQLite (`ApplicationContainer` reconstruit dans l'enfant).
- **Base** : une base SQLite fichier temporaire par test, créée par pytest dans `tmp_path` (sous `E:\EduNova-projet\.pytest-work\test_<nom-du-test>0\concurrency.db`), migrée par le parent, partagée par chemin absolu. Aucune base `.db` du projet n'est référencée.
- **Synchronisation explicite par fichiers** : chaque enfant touche `ready<i>` dès que son repository est construit ; le parent écrit `fire` lorsque tous sont prêts ; les enfants démarrent alors leur opération au même moment (écart réel de démarrage < quelques ms).
- **Collecte** : chaque enfant sérialise son résultat (id, statut, erreur) dans `result<i>.json` ; le parent vérifie `exitcode == 0` puis lit les résultats.
- **Holder de verrou** : processus dédié ouvrant une connexion brute, `BEGIN IMMEDIATE` + INSERT (verrou d'écriture réel), durée paramétrable.

## 4. Chemins exacts des bases temporaires

Pattern : `<tmp_path pytest>\concurrency.db`, par exemple :

```
E:\EduNova-projet\.pytest-work\test_two_processes_same_prepar0\concurrency.db
E:\EduNova-projet\.pytest-work\test_long_write_lock_releases_0\concurrency.db
E:\EduNova-projet\.pytest-work\test_persistent_write_lock_exh0\concurrency.db
```

(répertoires `.pytest-work\test_<test><n>\` de pytest ; créés puis gérés par pytest, jamais un `.db` du projet). Chemin absolu vérifié avant chaque exécution via `tmp_path` ; les workers reçoivent le chemin en argument picklé.

## 5. Commandes réellement exécutées

```
.venv/Scripts/python.exe -m pytest tests/integration/test_deliberation_concurrency_multiprocess.py -v
.venv/Scripts/python.exe -m pytest tests/integration/test_deliberation_concurrency_multiprocess.py -v   # seconde campagne
.venv/Scripts/python.exe -m ruff check tests/integration/test_deliberation_concurrency_multiprocess.py
```

Deux campagnes séquentielles (jamais concurrentes sur la même base) pour vérifier l'absence de flocon.

## 6. Sorties brutes des tests

Campagne 1 :

```
test_two_processes_same_preparation_create_single_row PASSED [  9%]
test_two_processes_different_tenants_no_contamination PASSED [ 18%]
test_sequential_preparations_return_same_deliberation PASSED  [ 27%]
test_new_record_version_creates_new_deliberation PASSED       [ 36%]
test_rejected_deliberation_blocks_preparation_on_same_record_version PASSED [ 45%]
test_two_processes_validate_only_one_succeeds PASSED          [ 54%]
test_validate_and_reject_simultaneously_only_one_transition PASSED [ 63%]
test_prepare_and_validate_concurrently_stay_consistent PASSED [ 72%]
test_long_write_lock_releases_and_save_succeeds_after_transient_busy PASSED [ 81%]
test_persistent_write_lock_exhausts_bounded_retries PASSED    [ 90%]
test_foreign_key_violation_is_propagated_without_idempotent_treatment PASSED [100%]
======================= 11 passed, 2 warnings in 48.51s =======================
```

Campagne 2 (stabilité) :

```
11 passed, 2 warnings in 54.72s
```

Ruff : aucune anomalie.

## 7. Résultats par scénario

| # | Scénario exigé | Test | Résultat |
|---|---|---|---|
| 1 | Deux processus préparent simultanément la même délibération | `test_two_processes_same_preparation_create_single_row` | Les deux processus réussissent ; une seule ligne en base. |
| 2 | Une seule ligne persistée | idem | `count == 1` vérifié. |
| 3 | Les deux processus récupèrent le même identifiant | idem | `results[0]["id"] == results[1]["id"]` vérifié (le perdant de la course reçoit l'id du gagnant via le chemin idempotent). |
| 4 | Aucun HTTP 500 ni IntegrityError non gérée | idem + tous les tests | `error is None` pour les deux processus ; aucune `IntegrityError` non traitée observée. |
| 5 | Deux tenants sans contamination | `test_two_processes_different_tenants_no_contamination` | 2 lignes (1 par tenant), ids distincts, aucune erreur. |
| 6 | Deux préparations séquentielles, même résultat | `test_sequential_preparations_return_same_deliberation` | Même id, 1 ligne. |
| 7 | Nouvelle version du dossier → nouvelle délibération | `test_new_record_version_creates_new_deliberation` | ids distincts, 2 lignes (record_version 1 et 2). |
| 8 | REJECTED bloque la préparation sur la même version | `test_rejected_deliberation_blocks_preparation_on_same_record_version` | Use case `PrepareDeliberation` : préparation → rejet → nouvelle préparation lève `ValueError` ; statut final REJECTED, 1 ligne. |

## 8. Concurrence avec le cycle de vie et vérification des événements d'audit

- **Double validation simultanée** (`test_two_processes_validate_only_one_succeeds`) : exactement 1 succès, 1 refus ; statut final VALIDATED, `version == 2` ; **exactement 1 événement d'audit** (`lifecycle_audit_events`, aggregate_type DELIBERATION) → aucune double transition, aucun événement dupliqué.
- **Validation + rejet simultanés** (`test_validate_and_reject_simultaneously_only_one_transition`) : exactement 1 succès ; statut final cohérent avec le gagnant ; `version == 2` (incrémentée une seule fois) ; exactement 1 événement d'audit.
- **Préparation + validation concurrentes** (`test_prepare_and_validate_concurrently_stay_consistent`) : la préparation réussit toujours ; la validation concurrente soit réussit (1 événement d'audit), soit est refusée proprement (0 événement) ; dans les deux issues, 1 seule ligne, statut et version cohérents.
- **Création PREPARED** : n'émet aucun événement d'audit (conforme à la conception : seules les transitions émettent) — vérifié par le décompte à 0 dans l'issue « validation perdue ».

Les garde-fous restent atomiques : `BEGIN IMMEDIATE` sérialise les transitions, la garde `version` attendue interdit la double application, l'événement d'audit est écrit dans la même transaction que l'UPDATE (aucun événement orphelin en cas d'échec).

## 9. Gestion des erreurs SQLite (résultats réels)

- **SQLITE_BUSY transitoire + reprise** (`test_long_write_lock_releases_and_save_succeeds_after_transient_busy`) : un processus détient un verrou d'écriture réel pendant 6 s. Le save du processus principal échoue une première fois (busy_timeout ~5 s), retente, et réussit juste après la libération ; durée totale mesurée < 12 s (bornée) ; 1 ligne écrite, aucune donnée résiduelle partielle.
- **Expiration du busy_timeout + épuisement des tentatives** (`test_persistent_write_lock_exhausts_bounded_retries`) : verrou détenu 20 s (au-delà de la fenêtre totale de retry 3 × 5 s ≈ 15,2 s). Le save lève `sqlite3.OperationalError: database is locked` en ~15,3 s (< 25 s : retries bornés confirmés) ; **0 ligne écrite** (absence de données résiduelles après échec).
- **Mesure de contrôle hors pytest** (base temporaire dédiée) : une insertion brute sous verrou de 8 s échoue à 5,56 s — le `PRAGMA busy_timeout = 5000` est réellement appliqué par connexion. Observation notable : avec un verrou de 16 s, la 3e tentative (fenêtre ~11,2 s → 16,2 s) peut attraper la libération et réussir — le couple busy_timeout + retries bornés absorbe les verrous jusqu'à ~15 s.
- **Erreurs d'intégrité non liées à l'UNIQUE attendue** (`test_foreign_key_violation_is_propagated_without_idempotent_treatment`) : violation de clé étrangère réelle (élève inexistant) → `IntegrityError: FOREIGN KEY constraint failed` propagée immédiatement, 0 ligne. Aucun traitement idempotent indû.
- **SQLITE_LOCKED** : couvert par le chemin de code `_is_transient_lock` (tests unitaires 3.3.1 par injection, conservés et verts) ; non reproductible distinctement de BUSY en mode journal `delete` multi-processus, où SQLite remonte `database is locked` dans les deux familles de cas.

## 10. Vérification des bases persistantes

Après les deux campagnes :

```
684032  2026-12-11 23:19:05  edunova.db        (mtime/taile inchangés)
671744  2026-12-14 01:18:54  edunova_runtime.db (serveurs de dev préexistants, non sollicités)
729088  2026-12-13 16:40:18  edunova_test.db   (mtime/taille inchangés)
```

`edunova.db` et `edunova_test.db` : non ouverts en écriture. Aucune migration exécutée sur une base persistante. Les serveurs de développement (:8017/:5174) n'ont reçu aucune requête.

## 11. État Git final

```
Branche : fix/security-rbac-integrity-phase-3
HEAD    : 79d27c3 (inchangé)
Stash   : vide
```

`git status --short` (hors `frontend/styled-system/*` et logs) : identique à l'état initial des phases 3.1/3.2/3.3.1, plus le seul ajout de cette phase :

```
?? tests/integration/test_deliberation_concurrency_multiprocess.py
```

Aucun commit, aucun push, aucune modification de `main`, des branches distantes ou des PR.

## 12. Défauts éventuels

Aucun défaut fonctionnel bloquant découvert. Observations documentées (aucune correction appliquée, conformément au périmètre) :

1. **Hétérogénéité du type d'erreur du perdant d'une course de transition** : selon l'ordre d'entrée dans `BEGIN IMMEDIATE`, le perdant d'une double validation reçoit soit `DeliberationConcurrencyError` (garde SQL `rowcount != 1`), soit `ValueError` (« Seule une deliberation preparee peut etre validee », garde d'entité évaluée avant l'UPDATE). Les deux sont déjà mappés en HTTP 409/400/404 par `academic_records.py` — **aucun 500 possible**. Si une sémantique 409 uniforme est souhaitée pour tout refus de course, ce serait un chantier distinct (à ne décider qu'en validation).
2. **Chronologie de reprise observée** : un verrou tiers libéré entre ~15 s et ~15,2 s peut être absorbé par la 3e tentative (comportement bénéfique, mesuré à 16,09 s de succès total) ; au-delà, l'échec est borné et propre (~15,3 s).
3. Aucune donnée résiduelle après échec (vérifié par `COUNT(*) == 0` dans chaque test d'échec) ; aucun événement d'audit dupliqué ou orphelin.

## 13. Risques résiduels

1. Les tests de verrouillage reposent sur des minutées (6 s / 20 s) ; sur une machine très chargée, les bornes d'assertion (< 12 s / < 25 s) laissent une marge confortable mais non infinie.
2. Le chemin `DeliberationConcurrencyError` de la double validation n'est atteignable que si la garde d'entité est contournée ; en pratique c'est la garde d'entité qui parle en premier. Comportement cohérent mais à connaître pour les tests futurs.
3. La contention n'est testée qu'en journal `delete` (WAL exclu par consigne) ; un passage futur en WAL modifierait les profils BUSY/LOCKED et demanderait une revalidation.

## 14. Avis technique

**VALIDÉ AVEC RÉSERVES** — la correction de la Phase 3.3.1 est confirmée robuste en concurrence réelle multi-processus (11/11, deux campagnes, zéro flocon, zéro 500, zéro double transition, zéro événement dupliqué, isolation multi-tenant respectée, retries bornés vérifiés avec verrous réels). Les réserves sont documentées (hétérogénéité du type d'erreur du perdant, tests minutés, journal non-WAL) et ne bloquent pas ; elles relèvent de décisions distinctes.

---

Fin de la Phase 3.3.2. Aucune correction appliquée, aucun commit, aucune migration. En attente de la revue du rapport et d'une autorisation explicite avant la Phase 3.4.
