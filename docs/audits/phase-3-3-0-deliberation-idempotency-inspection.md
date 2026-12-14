# Phase 3.3.0 — Inspection : idempotence concurrentielle des délibérations

Lecture seule. Branche `fix/security-rbac-integrity-phase-3` @ `79d27c3`, modifications locales préservées (36+ entrées `git status` inchangées), aucun fichier modifié hors ce rapport, bases `edunova.db` (684 032 o, mtime 2026-12-11), `edunova_test.db` (729 088 o, mtime 2026-12-13) et `edunova_runtime.db` intactes.

## 1. Cartographie du workflow

### Routes — `src/presentation/api/routes/academic_records.py` (prefix `/academic-records`, :90-92)

| Route | Lignes | Rôle requis | Effet |
|---|---|---|---|
| `GET /{student_id}/{academic_period_id}/deliberation` | 186-224 | ADMIN | **Crée** la délibération si absente (opération d'écriture sur verbe GET) |
| `POST /deliberations/{id}/validate` | 226-279 | ADMIN, DIRECTION | Transition PREPARED → VALIDATED |
| `POST /deliberations/{id}/reject` | 282-320 | ADMIN, DIRECTION | Transition PREPARED → REJECTED |

Schémas : `ValidateDeliberationRequest` (:224, `expected_version ≥ 1`), `RejectDeliberationRequest` (:272, version + motif obligatoire), `DeliberationResponse`.

### Use cases — `src/academic/application/use_cases/`
- `prepare_deliberation.py:16-82` : lit le dossier (`find_by_student_and_period`, tenant-scopé), exige `VALIDATED`, recalcule les agrégats, **recherche l'existant** (`find_for_record`, :47-49), retourne l'existant (REJECTED → ValueError :51-56) sinon **insère** (`save`, :78).
- `validate_deliberation.py` : relectures (dossier source + versions) puis `repository.validate`.
- `reject_deliberation.py` : motif obligatoire (DM-030) puis `repository.reject`.
- Exception dédiée : `exceptions/deliberation_concurrency.py` (`DeliberationConcurrencyError(RuntimeError)`).

### Entité — `src/academic/domain/entities/deliberation.py:26-63`
`@dataclass(frozen)`, `version ≥ 1` (défaut 1), statuts PREPARED/VALIDATED/ISSUED/REJECTED, invariants (VALIDATED signée, REJECTED motivée, ISSUED liée à un bulletin). Transitions `validate`/`reject`/`issue` (:120-186) via `create_lifecycle_event` (`allowed_roles={ADMIN, DIRECTION}`). Décision déterministe : `deliberation_engine.py:13-35` (policy sur moyenne + matières échouées).

### Repository — `src/infrastructure/repositories/sqlite_deliberation_repository.py`
| Méthode | Lignes | Transaction |
|---|---|---|
| `save` | 21-61 | **INSERT simple** (aucun `BEGIN IMMEDIATE`, aucune capture d'erreur) ; événement d'audit éventuel dans la même connexion |
| `find_for_record` | 69-88 | lecture autonome, `ORDER BY version DESC LIMIT 1` |
| `validate` | 119-171 | `BEGIN IMMEDIATE` + relecture + UPDATE conditionnel (`status='PREPARED' AND version=?`) + audit |
| `reject` | 173-231 | idem (`lifecycle_status='PREPARED' AND version=?`) |

### Contraintes SQL — `migrations/versions/migration_028_deliberations.py:7-31`
`UNIQUE (tenant_id, student_id, academic_period_id, record_version, version)` (:20) ; CHECK `decision`/`status`/`version > 0` ; FK vers students et academic_periods ; PK composite `(tenant_id, id)`. Migration 029 : validation (validated_by/at). `lifecycle_status` : migration 051. Aucun index supplémentaire dédié ; la contrainte UNIQUE sert aussi de clé de recherche.

### Connexions — `src/infrastructure/persistence/database.py:12-31`
`:memory:` → une connexion unique partagée (`check_same_thread=False`). Fichier → nouvelle connexion par `connect()`, **timeout sqlite3 par défaut (5 s)**, `PRAGMA foreign_keys=ON` uniquement. **Ni `busy_timeout`, ni WAL, ni `BEGIN IMMEDIATE` dans `save`.**

### Câblage
`dependencies/__init__.py:337,345,517` ; overrides `app.py:462,464,497` (prepare/validate/reject correctement surchargés — pas d'incident de conteneur global ici).

## 2. Analyse de concurrence

**Scénario confirmé (course TOCTOU sur la préparation)** :
1. Deux `GET .../deliberation` simultanés, même (tenant, élève, période, dossier VALIDATED version N).
2. Les deux `find_for_record` (connexions distinctes, lectures en autocommit) → `None`.
3. Les deux `save` → INSERT de `version=1` pour la même clé.
4. La contrainte UNIQUE (:20) rejette le second → `sqlite3.IntegrityError` non capturée → **HTTP 500**.

Analyse des autres cas :
| Cas | Comportement actuel |
|---|---|
| Doubles soumissions / retry client / timeout puis renvoi | Même course que ci-dessus ; en séquentiel, idempotent (find_for_record) |
| Même opération, contenus différents | Impossible côté métier si `record_version` identique (calcul déterministe depuis le même dossier) ; un changement de dossier change `record_version` → clé différente, pas de conflit |
| Transaction interrompue | INSERT + audit dans un même contexte de connexion → commit/rollback atomique, pas de résultat partiel |
| `SQLITE_BUSY`/`SQLITE_LOCKED` | `BEGIN IMMEDIATE` de validate/reject et tout écriture concurrente peuvent lever `OperationalError` après 5 s — **non gérée** → 500 ; pas de WAL ni `busy_timeout` |
| Lectures incohérentes | find_for_record hors transaction : acceptable en lecture, dangereux uniquement en course avec save (cas ci-dessus) |
| Duplication d'effets secondaires | La création n'a pas d'effet externe ; validate/reject sont protégés par verrou + version optimiste (rowcount != 1 → 409) |

## 3. Évaluation de l'idempotence actuelle

- **Identité d'opération** : dérivée côté serveur `(tenant_id, student_id, academic_period_id, record_version)` + `version=1` — pas de clé d'idempotence client, pas d'empreinte de requête.
- **Séquentiel** : idempotent (même clé → entité existante retournée) ; prouvé par `tests/unit/academic/application/use_cases/test_prepare_deliberation.py:136-146` (fake repository, hors SQLite).
- **Concurrent** : **non idempotent en contrat HTTP** — la UNIQUE protège l'intégrité des données mais transforme la course en 500. Une contrainte UNIQUE seule ne garantit pas l'idempotence : confirmé.
- **REJECTED** : refus métier (400) conformément à la règle « corriger le dossier pour une nouvelle version » (use case :51-56 ; test unitaire :167+).
- **Nouvelle version** : changement de `record_version` → nouvelle ligne (test unitaire :148-165).
- **Audit** : la création PREPARED ne produit **aucun événement** `lifecycle_audit_events` (seuls validate/reject/issue en produisent) — incohérence de traçabilité à documenter (décision métier).

## 4. Gestion des erreurs

| Erreur | Traitement actuel | HTTP produit |
|---|---|---|
| `sqlite3.IntegrityError` dans `save` | Aucune (:37-58) | **500** |
| `DeliberationConcurrencyError` | Route prepare : non capturée (seul ValueError, :199-205) ; routes validate/reject : 409 (:244, :305+) | 500 / 409 |
| `OperationalError` (BUSY/LOCKED) | Nulle part | 500 |
| Rollback | Garanti par le context manager de connexion en cas d'exception | — |
| Fuite d'informations | Aucun handler global trouvé (`add_exception_handler` absent de app.py) ; corps 500 générique — pas de fuite, mais perte de sémantique | — |

## 5. Inventaire des tests existants

| Test | Couverture | Limite |
|---|---|---|
| `tests/unit/academic/application/use_cases/test_prepare_deliberation.py` (7 tests) | Idempotence séquentielle, nouvelle version après changement de dossier, refus REJECTED, calcul | Fake repository — ni SQLite, ni contrainte UNIQUE, ni concurrence |
| `tests/integration/test_fifty_decisions_lifecycles_http.py:205-266` | reject puis validate interdit (409), impacts billing | Pas de course ; la référence IntegrityError :458 concerne le rollback des transfers d'enrollment, pas les délibérations |
| `tests/integration/test_academic_record_http_sqlite.py` | Flux dossier/délibération de bout en bout | Séquentiel uniquement |

**Manquants** (stratégie : base SQLite **fichier temporaire** isolée — indispensable car `:memory:` partage une seule connexion et sérialiserait artificiellement les threads ; `tempfile` contrôlé, jamais les bases réelles) :
1. Deux threads/muléettes concurrentes sur le même `prepare` → 1 seule ligne, aucune 500, même `deliberation_id`.
2. Deux préparations concurrentes après changement de `record_version` → deux lignes distinctes.
3. Répétition séquentielle → résultat initial, un seul INSERT (niveau SQLite cette fois).
4. Retry après « timeout » (délai artificiel entre find et save) → pas de doublon.
5. `save` sur clé déjà présente avec contenu différent → refus contrôlé, état inchangé.
6. `BEGIN IMMEDIATE` + contention simulée → `OperationalError` traitée (retry borné) ou 409/503 sémantique, jamais 500 muet.
7. Validate/reject concurrents sur la même version → un seul succès, second en 409.
8. Aucun effet de bord dupliqué : comptage `lifecycle_audit_events`.
9. Isolation tenant : même (student, period) dans deux tenants → deux délibérations indépendantes.

## 6. Comparaison des solutions correctives (sans implémentation)

| # | Solution | Intégrité | Simplicité | Performance | Compatibilité | Migration |
|---|---|---|---|---|---|---|
| S1 | Dans `save` : `BEGIN IMMEDIATE` (ou INSERT direct) + capture `IntegrityError` vérifiée (message/errno 19 sur la UNIQUE attendue) + relecture `find_for_record` + retour de l'existant si contexte identique ; retry borné (ex. 2-3 tentatives) si l'existante n'est pas encore visible (COMMIT concurrent en cours) ; autres erreurs propagées | Forte (UNIQUE conservée) | Élevée — pattern déjà présent dans `sqlite_report_card_repository.py:164` et validate/reject du même fichier | Bonne (une relecture uniquement en conflit) | SQLite pure | Aucune |
| S2 | Clé d'idempotence client persistée + empreinte de requête | Forte | Faible (nouvelle colonne, contrat API, migration) | Bonne | SQLite | Migration 056 requise |
| S3 | Verrouillage + retry : `busy_timeout` explicite, retries bornés sur `OperationalError`, éventuellement WAL | Moyenne seule (ne résout pas la course applicative) | Moyenne | Variable | Sensible (WAL change sauvegardes/réplication) | Aucune (PRAGMA) |
| S4 | S1 + durcissement S3 (busy_timeout + retry borné BUSY) | Forte | Moyenne | Bonne | SQLite pure, WAL à décider en Phase 3.5 (R6) | Aucune |

**Recommandation : S4** — S1 comme cœur (cohérent avec l'architecture et les patterns existants), S3 en durcissement prudent (`busy_timeout` sans changement de journal), S2 écartée (identité d'opération déjà dérivée du serveur ; une clé client ajouterait surface d'erreur sans bénéfice prouvé).

## 7. Plan d'implémentation recommandé (sous-phases, non commencé)

1. **3.3.1** — `SQLiteDeliberationRepository.save` : capture contrôlée de `IntegrityError` (vérifier errno 19 + table/constraint), relecture `find_for_record`, retour existant si (tenant, student, period, record_version) identiques ; retry borné ; propagation du reste. Option : `busy_timeout` sur `connect()`.
2. **3.3.2** — Tests de concurrence (liste §5) sur base fichier temporaire + non-régression (unit prepare, fifty_decisions, academic_record_http).
3. **3.3.3** — Rapport `phase-3-3-deliberation-concurrency.md`.

## 8. Fichiers potentiellement concernés

- `src/infrastructure/repositories/sqlite_deliberation_repository.py` (cœur du correctif)
- `src/infrastructure/persistence/database.py` (:12-31, si `busy_timeout`)
- `src/presentation/api/routes/academic_records.py` (:186-224, si mapping d'erreur complémentaire)
- Nouveau : `tests/integration/test_deliberation_concurrency.py`
- Non concernés : entité, use cases, contrainte UNIQUE (à conserver telle quelle)

## 9. Risques résiduels et décisions métier

1. **Verbe GET créant une ressource** (:186) : sémantique HTTP discutable (un proxy peut rejouer un GET) — c'est précisément ce qui rend la course probable. Renommer en POST serait une rupture d'API → décision métier.
2. **Aucun événement d'audit à la création PREPARED** : à confirmer (traçabilité « qui a préparé » existe via `created_by`, mais pas dans `lifecycle_audit_events`).
3. **WAL** :_reporté à Phase 3.5 (R6) — impact sauvegardes/stockage réseau à évaluer.
4. **REJECTED bloque la même version de dossier** : règle confirmée par tests, à re-confirmer comme définitive.

## 10. Protections respectées

Aucun fichier modifié hors ce rapport. Aucune base touchée (`edunova.db`, `edunova_test.db`, `edunova_runtime.db` : tailles et mtimes vérifiés en fin d'inspection). Aucune exécution de test, aucun commit/push/merge/reset, aucune PR ni branche distante modifiée, artefacts `styled-system` et logs intacts. Inspection réalisée uniquement par lecture de fichiers et greps.
