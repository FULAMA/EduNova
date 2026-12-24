# EduNova — Phase 2G-B : validation complémentaire et fiabilisation

**Date :** 18 décembre 2026  
**Workspace :** `E:\EduNova-adr-implementation`  
**Branche :** `codex/adr-002-003-004-implementation`  
**HEAD observé :** `23baf6ec8cd4a2b5b513c68a9503ace74ce03665`  
**Décision : PASS WITH CONDITIONS**

## Synthèse

Les tests HTTP d’admission, les deux scénarios de rollback, la concurrence de conversion, l’identité, l’isolation tenant, les huit profils, la migration SQLite, la reprise après migration et les échecs de pièces ont été exécutés sur des bases temporaires. La suite ciblée termine avec **19 tests réussis**. Les tests frontend de composant terminent avec **3 tests réussis** et le lint ciblé est propre.

Le contrôle PostgreSQL 091→092 est repris du rapport précédent, où il a été exécuté sur un cluster PostgreSQL 17 jetable au même HEAD. Il n’a pas été rejoué dans cette session. Le test navigateur Secrétariat / Direction reste bloqué : aucun serveur frontend/API n’était disponible et la contrainte « n’arrête aucun processus » empêche de lancer un serveur temporaire qu’il faudrait ensuite arrêter.

Un échec initial provenait d’une assertion de test de conversion rangée dans le scénario de stockage. Elle a été replacée dans le test de conversion; le contrôle de stockage a ensuite été étendu pour injecter une panne d’écriture. Aucun défaut métier du logiciel n’a été révélé par les essais exécutés.

## État et protection du dépôt

Au début : branche et HEAD conformes, index vide, **62 fichiers suivis déjà modifiés**, **42 chemins non suivis** (dont les 39 chemins déjà présents demandés à préserver). À la fin : les 62 fichiers suivis restent modifiés, aucun n’a été édité par ce lot; les 39 chemins initiaux restent présents. Les ajouts de ce lot sont le test SQLite de migration/redémarrage et ce rapport; le test de matrice admissions existant a été complété.

Aucune base persistante n’a été ouverte pour écriture, aucun processus n’a été arrêté, aucun commit/push n’a été fait, et `main` n’a pas été touchée. L’index reste vide. Les tests métier utilisent SQLite en mémoire ou un fichier temporaire créé sous `pytest`.

## Contrôles V01–V16

### V01 — Annulation HTTP — PASS

- **Test exécuté :** `test_http_rejects_invalid_targets_stale_versions_and_cancelled_conversion`; requête d’annulation avec motif, lecture de l’historique puis tentative de conversion.
- **Commande :** `.\.venv\Scripts\python.exe -m pytest tests/integration/test_admissions_http.py tests/integration/test_admissions_validation_matrix.py tests/unit/admissions/domain/test_admission_application.py tests/unit/infrastructure/persistence/migrations/test_migration_092_upgrade_restart.py tests/unit/infrastructure/persistence/migrations/test_annual_promotion_outbox_migration.py tests/unit/infrastructure/persistence/test_postgresql_schema.py -q`
- **Résultat :** annulation HTTP 200, état `CANCELLED`, événement correspondant dans l’historique; conversion ensuite refusée HTTP 409.
- **Fichier concerné :** `tests/integration/test_admissions_validation_matrix.py`.
- **Défaut/correction :** aucun défaut applicatif; assertion de non-conversion explicitement couverte.
- **Risque résiduel :** parcours testé par `TestClient`, pas par navigateur.

### V02 — Expiration HTTP — PASS

- **Test exécuté :** `test_http_expiration_and_refusal_are_policy_gated_and_terminal`.
- **Commande :** commande pytest ciblée ci-dessus.
- **Résultat :** une candidature dont la date est antérieure à la limite de la politique est expirée par l’opération HTTP autorisée; compteur `expired_count=1`, état `EXPIRED`, conversion HTTP 409.
- **Fichier concerné :** `tests/integration/test_admissions_validation_matrix.py`.
- **Défaut/correction :** aucun défaut trouvé.
- **Risque résiduel :** date synthétique injectée directement dans la base temporaire; pas de test d’ordonnanceur, car l’expiration est une action explicite.

### V03 — Conversion rejetée avant acceptation — PASS

- **Test exécuté :** `test_http_rejects_invalid_targets_stale_versions_and_cancelled_conversion`.
- **Commande :** commande pytest ciblée ci-dessus.
- **Résultat :** conversion d’un brouillon non accepté refusée HTTP 409 avant la transition d’acceptation.
- **Fichier concerné :** `tests/integration/test_admissions_validation_matrix.py`.
- **Défaut/correction :** assertion ajoutée au scénario HTTP; aucun changement applicatif.
- **Risque résiduel :** aucun autre canal d’accès n’a été testé par navigateur.

### V04 — Concurrence de conversion — PASS

- **Test exécuté :** `test_http_concurrent_conversion_returns_one_creation_and_one_idempotent_replay`, avec deux clients et une barrière concurrente.
- **Commande :** commande pytest ciblée ci-dessus.
- **Résultat :** deux réponses HTTP 200; exactement une réponse `already_converted=false` et une `true`; la base temporaire contient un seul élève, une seule inscription et une seule affectation.
- **Fichier concerné :** `tests/integration/test_admissions_validation_matrix.py`.
- **Défaut/correction :** aucun doublon observé; test de concurrence ajouté.
- **Risque résiduel :** concurrence de threads dans un seul processus SQLite, pas de charge multi-processus ni PostgreSQL.

### V05 — Rollback après échec d’affectation — PASS

- **Test exécuté :** `test_http_conversion_rolls_back_student_and_enrollment_when_assignment_fails`; le failpoint écrit l’inscription puis lève une erreur avant l’affectation.
- **Commande :** commande pytest ciblée ci-dessus.
- **Résultat :** HTTP 503; zéro élève, inscription ou affectation partielle; candidature toujours acceptée et non convertie.
- **Fichier concerné :** `tests/integration/test_admissions_validation_matrix.py`.
- **Défaut/correction :** atomicité démontrée, aucun correctif applicatif requis.
- **Risque résiduel :** panne injectée sur le dépôt SQLite, pas sur le stockage PostgreSQL.

### V06 — Rollback après échec du marquage de conversion — PASS

- **Test exécuté :** `test_http_conversion_rolls_back_all_writes_when_conversion_marker_fails`; déclencheur SQLite temporaire qui refuse la mise à jour de `converted_at`.
- **Commande :** commande pytest ciblée ci-dessus.
- **Résultat :** HTTP 500; aucune ligne élève, inscription ou affectation partielle; état de candidature inchangé; après retrait du déclencheur, la reprise retourne HTTP 200.
- **Fichier concerné :** `tests/integration/test_admissions_validation_matrix.py`.
- **Défaut/correction :** rollback et reprise démontrés, aucun correctif applicatif requis.
- **Risque résiduel :** la panne simulée est une contrainte SQLite; les erreurs de serveur PostgreSQL ne sont pas couvertes par ce scénario.

### V07 — Résolution d’identité — PASS

- **Tests exécutés :** `test_http_identity_resolution_is_tenant_scoped_and_requires_duplicate_review` et le parcours HTTP complet `test_secretariat_can_prepare_but_only_direction_can_decide_and_convert`.
- **Commande :** commande pytest ciblée ci-dessus.
- **Résultat :** identifiant d’élève d’un autre tenant refusé HTTP 404; nom incompatible dans le tenant refusé HTTP 409; homonyme traité comme nouveau dossier refusé HTTP 422 sans motif, puis accepté après justification.
- **Fichiers concernés :** `tests/integration/test_admissions_validation_matrix.py`, `tests/integration/test_admissions_http.py`.
- **Défaut/correction :** aucun défaut observé.
- **Risque résiduel :** les cas de noms proches et les règles de rapprochement en production réelle demandent un jeu de données plus large.

### V08 — Isolation inter-tenant — PASS

- **Tests exécutés :** `test_http_identity_resolution_is_tenant_scoped_and_requires_duplicate_review`, `test_secretariat_can_prepare_but_only_direction_can_decide_and_convert`.
- **Commande :** commande pytest ciblée ci-dessus.
- **Résultat :** lecture de candidature, téléchargement de pièce et résolution vers une identité d’un autre tenant refusés HTTP 404; aucune donnée n’est exposée au tenant appelant.
- **Fichiers concernés :** les deux fichiers de tests d’intégration admissions ci-dessus.
- **Défaut/correction :** aucun défaut observé.
- **Risque résiduel :** couverture limitée aux routes admission testées, pas à toutes les routes ERP.

### V09 — Matrice des permissions des huit rôles — PASS

- **Test exécuté :** `test_admission_permissions_are_enforced_for_all_eight_profiles`, pour `ADMIN`, `DIRECTION`, `SECRETARIAT`, `TEACHER`, `ACCOUNTANT`, `CASHIER`, `PARENT`, `STUDENT`; complété par les vérifications de rôle du parcours HTTP d’admission.
- **Commande :** commande pytest ciblée ci-dessus.
- **Résultat :** droits de lecture, gestion de politique, création, décision et pièces vérifiés sur chaque profil; seuls les profils autorisés passent les contrôles, les autres reçoivent HTTP 403.
- **Fichiers concernés :** les deux fichiers de tests d’intégration admissions ci-dessus.
- **Défaut/correction :** aucun défaut observé dans le périmètre admissions.
- **Risque résiduel :** ce n’est pas une matrice exhaustive des permissions de tous les modules.

### V10 — Migration SQLite 091→092 — PASS

- **Test exécuté :** `test_sqlite_upgrade_091_to_092_preserves_invitation_and_reopens_idempotently`, sur un fichier SQLite temporaire créé par `tmp_path`.
- **Commande :** commande pytest ciblée ci-dessus.
- **Résultat :** le schéma initial est bien 091; l’initialiseur applique 092; invitation préexistante conservée; table d’admission présente; `PRAGMA integrity_check` retourne `ok`.
- **Fichier créé :** `tests/unit/infrastructure/persistence/migrations/test_migration_092_upgrade_restart.py`.
- **Défaut/correction :** le test a requis un commit explicite de la fixture avant fermeture; corrigé dans le test, aucun défaut de migration constaté.
- **Risque résiduel :** SQLite uniquement pour cette exécution.

### V11 — Migration PostgreSQL 091→092 sur serveur jetable — PASS, preuve antérieure

- **Test exécuté :** preuve précédente conservée dans `docs/audits/implementation/phase-2g-b-validation-complement.md`, §5 : PostgreSQL 17 local sur répertoire/port jetables, installation neuve et mise à niveau synthétique 091→092 via `PostgreSQLDatabase.initialize()`.
- **Commande :** initialiseur `PostgreSQLDatabase.initialize()` appelé par le script de validation temporaire; la ligne de commande shell complète n’a pas été archivée dans le rapport précédent.
- **Résultat enregistré :** schéma frais 092 créé; migration synthétique 091→092 appliquée; `admission_applications` et le rôle `SECRETARIAT` présents. La preuve porte sur le schéma et non sur les parcours métier PostgreSQL.
- **Fichiers concernés dans cette session :** aucun fichier applicatif; preuve antérieure citée.
- **Défaut/correction :** aucun défaut observé dans cette preuve.
- **Risque résiduel :** test non rejoué dans cette session et commande shell originale non conservée; les workflows métier PostgreSQL et le redémarrage PostgreSQL n’ont pas été vérifiés. Le répertoire de données temporaire mentionné dans le rapport précédent demeure présent, serveur arrêté; une tentative de suppression avait été bloquée par le contrôle automatique et n’a pas été contournée.

### V12 — Redémarrage après migration — PASS pour SQLite

- **Test exécuté :** seconde initialisation avec un nouvel objet `SQLiteDatabase` sur le même fichier migré, dans `test_sqlite_upgrade_091_to_092_preserves_invitation_and_reopens_idempotently`.
- **Commande :** commande pytest ciblée ci-dessus.
- **Résultat :** version reste 092, invitation intacte, `integrity_check=ok`; l’initialisation répétée ne réapplique pas la migration.
- **Fichier concerné :** `tests/unit/infrastructure/persistence/migrations/test_migration_092_upgrade_restart.py`.
- **Défaut/correction :** aucun défaut observé.
- **Risque résiduel :** redémarrage du processus PostgreSQL non rejoué sous la contrainte de ne pas arrêter de processus.

### V13 — Erreurs de stockage et de chiffrement — PASS

- **Test exécuté :** `test_document_crypto_storage_errors_and_invalid_uploads_fail_closed`, complété par les cas de clé absente dans `test_secretariat_can_prepare_but_only_direction_can_decide_and_convert`.
- **Commande :** commande pytest ciblée ci-dessus.
- **Résultat :** échec d’écriture SQLite forcé par déclencheur → HTTP 500 générique, aucune pièce persistée; échec de chiffrement et de déchiffrement injectés → HTTP 503; clé absente → HTTP 503. Le fichier valide peut ensuite être enregistré et téléchargé normalement.
- **Fichiers concernés :** les deux fichiers de tests d’intégration admissions ci-dessus.
- **Défaut/correction :** test de panne d’écriture ajouté; aucune pièce partielle ne subsiste.
- **Risque résiduel :** simulation d’échec SQLite, pas panne physique de disque, permissions OS, volume plein ou panne réseau. Les erreurs DB non prévues retournent 500 générique.

### V14 — Upload inter-tenant et fichiers invalides — PASS

- **Tests exécutés :** `test_secretariat_can_prepare_but_only_direction_can_decide_and_convert`, `test_document_crypto_storage_errors_and_invalid_uploads_fail_closed` et la matrice des rôles.
- **Commande :** commande pytest ciblée ci-dessus.
- **Résultat :** téléchargement inter-tenant HTTP 404; Base64 invalide/vide HTTP 422; signature PDF incorrecte HTTP 415; dépassement de taille HTTP 413; upload autorisé puis téléchargement valide réussi.
- **Fichiers concernés :** les deux fichiers de tests d’intégration admissions ci-dessus.
- **Défaut/correction :** cas d’encodage vide/invalide et de panne d’écriture ajoutés au scénario isolé.
- **Risque résiduel :** les signatures PDF sont vérifiées; aucune analyse antivirale ou inspection approfondie de contenu n’est simulée.

### V15 — Parcours navigateur Secrétariat / Direction — BLOCKED

- **Vérifications faites :** inventaire des tests Playwright et contrôle des ports locaux; aucun listener sur 5173, 5178 ou 8017; aucun onglet EduNova ouvert dans le navigateur disponible.
- **Commande :** `Get-NetTCPConnection -State Listen -LocalPort 5173,5178,8017 -ErrorAction SilentlyContinue` (aucun résultat). `rg --files frontend | rg "playwright|e2e"` confirme l’existence de tests E2E, mais aucun test Secrétariat / Direction correspondant n’a été exécuté.
- **Résultat :** aucun vrai parcours navigateur exécuté. Les tests `TestClient` et Vitest ne sont pas présentés comme des tests navigateur.
- **Fichiers concernés :** aucun.
- **Défaut/correction :** impossible de valider l’interface réelle sans serveur disponible. Lancer un serveur temporaire puis l’arrêter contreviendrait à « n’arrête aucun processus ».
- **Risque résiduel :** navigation réelle, console navigateur, responsive et interactions Secrétariat / Direction restent à vérifier.

### V16 — Deux avertissements React — PASS pour la régression de composant

- **Tests exécutés :** test de composant `AdmissionsPage.test.tsx` (3 tests), et lint ciblé.
- **Commandes :** `npm run lint -- src/features/admissions/AdmissionsPage.tsx src/features/admissions/AdmissionsPage.test.tsx src/features/admissions/admission.service.ts` puis `npm run test -- src/features/admissions/AdmissionsPage.test.tsx`, depuis `frontend`.
- **Résultat :** lint sans sortie d’avertissement; 1 fichier de test et 3 tests réussis, sans avertissement React observé. Le test couvre sélection d’un brouillon et réinitialisation du formulaire.
- **Fichiers concernés :** aucun fichier source modifié dans cette validation complémentaire; les changements de composant étaient déjà présents avant ce lot.
- **Défaut/correction :** la correction antérieure déplace la synchronisation du formulaire vers les actions de l’utilisateur; aucune régression détectée.
- **Risque résiduel :** test de composant, pas inspection de la console d’un vrai navigateur (bloquée en V15).

## Commandes et résultat consolidé

- `.\.venv\Scripts\ruff.exe check tests/integration/test_admissions_validation_matrix.py tests/unit/infrastructure/persistence/migrations/test_migration_092_upgrade_restart.py` — **PASS**, aucune sortie.
- `.\.venv\Scripts\python.exe -m pytest tests/integration/test_admissions_http.py tests/integration/test_admissions_validation_matrix.py tests/unit/admissions/domain/test_admission_application.py tests/unit/infrastructure/persistence/migrations/test_migration_092_upgrade_restart.py tests/unit/infrastructure/persistence/migrations/test_annual_promotion_outbox_migration.py tests/unit/infrastructure/persistence/test_postgresql_schema.py -q` — **19 passed**, 2 avertissements de dépendances, 52,77 s.
- Lint Oxlint ciblé — **PASS**, aucun avertissement.
- Vitest ciblé `AdmissionsPage.test.tsx` — **3 passed**.
- Vrai Playwright E2E Secrétariat / Direction — **BLOCKED**, non exécuté.

Les deux avertissements Python sont externes à EduNova : dépréciation de `opentelemetry._logs` dans la télémétrie FastAPI et dépréciation de l’intégration `httpx` dans Starlette `TestClient`.

## Décision CTO

**PASS WITH CONDITIONS.** Les preuves HTTP, les transactions, les permissions, l’isolation, les uploads, la migration SQLite et la reprise après migration sont concluantes. La preuve PostgreSQL antérieure est cohérente avec le HEAD courant, mais sa commande d’exécution n’a pas été archivée et elle n’a pas été rejouée. Le parcours navigateur Secrétariat / Direction reste bloqué faute de serveurs déjà disponibles et compte tenu de l’interdiction d’arrêter un processus.

Lot B livré. Aucun travail du Lot C n’a été commencé. Attendre la revue CTO avant toute suite.
