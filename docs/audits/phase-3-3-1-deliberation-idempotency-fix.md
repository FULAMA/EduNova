# Phase 3.3.1 — Correction de l'idempotence des délibérations

Statut : implémentation terminée, en attente de validation explicite avant Phase 3.3.2.
Branche : `fix/security-rbac-integrity-phase-3` @ `79d27c3` (aucun commit créé).

## 1. État initial du dépôt

- Branche vérifiée avant modification : `fix/security-rbac-integrity-phase-3`, HEAD `79d27c3` (référence autorisée).
- État Git : modifications locales préexistantes des phases 3.1 et 3.2 préservées telles quelles (aucun `checkout`, `restore`, `reset` ni `stash` exécuté).
- Rapports d'audit préexistants (`docs/audits/phase-3-3-0-deliberation-idempotency-inspection.md`, `phase-3-2-*.md`, `phase-3-1-financial-rbac.md`) intacts.
- Artefacts `frontend/styled-system/*` et logs : non modifiés par cette phase, exclus des changements fonctionnels.

## 2. Fichiers modifiés (Phase 3.3.1 uniquement)

| Fichier | Nature | Contenu |
|---|---|---|
| `src/infrastructure/repositories/sqlite_deliberation_repository.py` | Modifié | `save()` réécrit en boucle de retry idempotente ; helpers `_is_expected_unique_conflict`, `_is_transient_lock`, `_find_conflicting_existing` (lignes 19-20, 27-46, 90-133) |
| `src/infrastructure/persistence/database.py` | Modifié | `PRAGMA busy_timeout = 5000` ajouté dans les deux branches de `SQLiteDatabase.connect()` (lignes 24 et 35 : base `:memory:` et base fichier) |
| `tests/integration/test_deliberation_save_idempotency.py` | Créé | 11 tests ciblés d'idempotence et de contention (bases SQLite temporaires pytest uniquement) |
| `docs/audits/phase-3-3-1-deliberation-idempotency-fix.md` | Créé | Le présent rapport |

Aucune route HTTP modifiée : le comportement concurrent ne produit plus d'`IntegrityError` non gérée, donc plus de HTTP 500 pour une double préparation identique. Le GET de préparation existant est conservé, le contrat HTTP est inchangé. La migration 028 et sa contrainte UNIQUE ne sont pas touchées.

## 3. Stratégie transactionnelle

`save()` (`sqlite_deliberation_repository.py:27-46`) délègue l'insertion à `_insert()` (ancien corps de `save`, inchangé dans sa logique SQL) dans une boucle bornée :

1. Tentative d'insertion transactionnelle (comportement préexistant préservé).
2. En cas de conflit attendu sur la contrainte UNIQUE de la migration 028, relecture de la délibération existante via `find_for_record` puis vérification de concordance des quatre champs métier : tenant, élève, période, version du dossier.
3. Si la ligne existante représente effectivement la même opération métier, elle est retournée comme résultat idempotent (une seule ligne en base).
4. Si la ligne n'est pas encore visible (transaction concurrente non commitée) ou si la concordance échoue, retry avec délai croissant (0,05 s puis 0,1 s), maximum 3 tentatives.
5. Après épuisement des tentatives sans résolution, la dernière erreur d'origine est relevée : aucune incohérence de données n'est masquée.

Garde-fous de `_find_conflicting_existing` (lignes 111-133) :

- `record_version is None` → retour `None` (la valeur ne peut pas correspondre à une clé UNIQUE exploitable ; l'erreur d'origine sera propagée).
- Divergence de tenant, d'élève, de période ou de version → retour `None` (pas de retour trompeur d'une ressource d'un autre contexte).

## 4. Traitement des conflits UNIQUE

`_is_expected_unique_conflict` (`sqlite_deliberation_repository.py:90-99`) n'accepte qu'un profil précis :

- `exc.sqlite_errorcode & 0xFF == sqlite3.SQLITE_CONSTRAINT` (errno 19), **et**
- message contenant `UNIQUE constraint failed`, **et**
- message contenant `academic_deliberations.` (la contrainte cible les colonnes de cette table).

Sont donc explicitement exclus du traitement idempotent :

- les violations de clés étrangères (`FOREIGN KEY constraint failed`) ;
- les violations de CHECK (`CHECK constraint failed`) ;
- les violations UNIQUE d'une autre table ;
- toute `IntegrityError` sans code ni message identifiable.

Ces erreurs sont relevées après épuisement des retries bornés (elles ne peuvent pas être résolues par attente), avec rollback implicite du contexte de connexion : `count_rows == 0` vérifié par les tests.

## 5. Traitement des erreurs BUSY / LOCKED

`_is_transient_lock` (`sqlite_deliberation_repository.py:101-108`) identifie les erreurs transitoires par code (`SQLITE_BUSY` / `SQLITE_LOCKED` sur `sqlite_errorcode & 0xFF`) ou par message (`database is locked`, `database table is locked`). Ces erreurs déclenchent un retry borné (même boucle, 3 tentatives max, délais 0,05 s / 0,1 s). Toute autre `OperationalError` (erreur permanente : syntaxe, table absente, disque, etc.) est propagée immédiatement sans retry. Aucune boucle infinie.

## 6. Configuration du busy_timeout

- Valeur : `PRAGMA busy_timeout = 5000` (5 000 ms), appliquée à chaque connexion dans les deux branches de `SQLiteDatabase.connect()` (`database.py:24` pour `:memory:`, `database.py:35` pour les bases fichier).
- Justification : 5 s couvre largement les transactions courtes d'écriture d'EduNova tout en restant sous les timeouts HTTP ; c'est la valeur usuelle recommandée pour SQLite en accès concurrent modéré.
- Pas de passage en mode WAL (explicitement exclu par la consigne).
- Aucun changement du câblage des connexions au-delà du PRAGMA.

## 7. Tests ciblés exécutés et résultats bruts

Fichier : `tests/integration/test_deliberation_save_idempotency.py` — 11 tests, tous sur bases SQLite temporaires pytest (`fixture` `container` avec base en mémoire isolée par test ; aucune base persistante du projet utilisée).

Commande : `.venv/Scripts/python.exe -m pytest tests/integration/test_deliberation_save_idempotency.py -v`

```
test_expected_unique_conflict_returns_existing PASSED
test_saved_conflict_concordance_of_business_context PASSED
test_new_record_version_creates_new_row PASSED
test_unexpected_integrity_error_is_propagated PASSED
test_other_tenant_same_student_context_is_independent PASSED
test_transient_lock_error_is_retried_then_succeeds PASSED
test_persistent_lock_error_is_raised_after_bounded_retries PASSED
test_unique_conflict_without_visible_row_is_raised_after_bounded_retries PASSED
test_check_constraint_violation_is_not_treated_as_idempotent PASSED
test_concurrent_saves_create_a_single_row PASSED
test_busy_timeout_pragma_is_configured PASSED
======================= 11 passed, 2 warnings in 8.78s ========================
```

Couverture des scénarios exigés :

- Conflit UNIQUE attendu : `test_expected_unique_conflict_returns_existing` (double save séquentiel, même opération).
- Relecture et retour de l'existant : idem, plus `test_new_record_version_creates_new_row` (nouvelle version du dossier → nouvelle ligne).
- Concordance des données métier : `test_saved_conflict_concordance_of_business_context` ; le conflit avec un contexte divergent n'est pas traité comme idempotent.
- Conflit sur une autre contrainte : `test_check_constraint_violation_is_not_treated_as_idempotent` (IntegrityError `CHECK constraint failed` injectée au niveau `_insert`, propagée, zéro ligne écrite) et `test_unexpected_integrity_error_is_propagated` (FK/autre table).
- Erreurs BUSY/LOCKED : `test_transient_lock_error_is_retried_then_succeeds` (2 échecs transitoires puis succès) et `test_persistent_lock_error_is_raised_after_bounded_retries`.
- Nombre maximal de retries : `test_unique_conflict_without_visible_row_is_raised_after_bounded_retries` (3 appels à `_insert`, puis levée de l'erreur d'origine).
- Rollback et absence de modification après échec : `count_rows == 0` affirmé dans les tests d'échec ; les connexions passent par le context manager `connect()` préexistant.
- Concurrence (2 threads avec barrière, base fichier temporaire) : `test_concurrent_saves_create_a_single_row` — une seule ligne créée, le perdant de la course reçoit la délibération du gagnant.
- Busy_timeout effectif : `test_busy_timeout_pragma_is_configured`.
- Isolation multi-tenant : `test_other_tenant_same_student_context_is_independent` — un élève du tenant A et un homologue du tenant B produisent deux lignes distinctes, aucune contamination.

Remarque de conception du test CHECK : une violation de CHECK réelle est inatteignable via l'entité `Deliberation`, qui valide `record_version`, `version` et les statuts avant la persistance. Le test simule donc la violation au niveau `_insert` (monkeypatch), ce qui teste exactement le comportement du repository face à ce profil d'erreur.

## 8. Vérification des bases persistantes

`ls -la --time-style=full-iso edunova*.db` après exécution :

```
684032  2026-12-11 23:19:05  edunova.db
729088  2026-12-13 16:40:18  edunova_test.db
671744  (2026-12-14, serveur de dev)  edunova_runtime.db
```

Tailles et mtimes de `edunova.db` et `edunova_test.db` identiques aux valeurs relevées avant la phase : ces bases n'ont pas été ouvertes en écriture par les tests. `edunova_runtime.db` n'est touché que par les serveurs de développement déjà en arrière-plan (backend :8017, frontend :5174), qui n'ont reçu aucune requête de cette phase. Aucune migration exécutée ; aucun accès aux bases réelles depuis le code de test.

## 9. Risques résiduels

1. **Fermeture des connexions fichier** : le pattern préexistant `with self._database.connect()` ne ferme pas la connexion SQLite sous-jacente pour les bases fichier (le context manager ne commit/rollback que la transaction). Comportement inchangé par cette phase ; à traiter dans une phase dédiée si souhaité.
2. **Concurrence multi-processus** : le test de concurrence couvre 2 threads dans un même processus. La validation complète multi-processus (deux workers uvicorn simultanés) est réservée à la Phase 3.3.2 conformément à l'autorisation.
3. **Retry en cas de divergence non résolue** : si une ligne conflictuelle reste invisible pendant les 3 tentatives (transaction longue d'un tiers), l'erreur d'origine remonte. Avec `busy_timeout = 5000` + retries 0,05/0,1 s ce scénario est improbable mais non impossible ; un délai supérieur serait une décision métier.
4. **`record_version` nullable** : l'entité type `record_version` comme `int | None` ; un tel cas n'atteint pas le chemin idempotent et l'erreur d'origine est propagée (comportement sain, documenté).

## 10. Protections respectées

- Aucun commit, push, merge, rebase, cherry-pick, reset, clean, restore : confirmé (HEAD toujours `79d27c3`, mêmes modifications locales préexistantes).
- `main` et les branches distantes : non touchées. Aucune PR modifiée.
- Bases `edunova.db`, `edunova_dev.db`, `edunova_test.db`, `edunova_runtime.db` : non utilisées par les tests (bases pytest temporaires uniquement) ; mtimes vérifiés après exécution.
- Aucune migration créée ni exécutée ; contrainte UNIQUE de la migration 028 intacte ; pas de passage en WAL.
- Rapports d'audit préexistants et modifications locales préexistantes préservés.
- `frontend/styled-system/*` et logs : non modifiés par cette phase.
- Qualité statique sur les fichiers modifiés : `ruff check` OK, `mypy` OK (`Success: no issues found in 2 source files`).

Non-régression exécutée :

```
pytest tests/unit/academic/application/use_cases/test_prepare_deliberation.py
       tests/integration/test_fifty_decisions_lifecycles_http.py
       tests/integration/test_academic_record_http_sqlite.py
       tests/integration/test_report_card_repository.py -q
→ 36 passed

pytest tests/integration/test_billing_rbac_http.py -q
→ 10 passed   (le busy_timeout touche toutes les connexions : échantillon billing vérifié)
```

---

Fin de la Phase 3.3.1. En attente de validation explicite avant la Phase 3.3.2 (tests de concurrence complets).
