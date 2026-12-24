# EduNova — Phase 2G-B : validation et écarts

**Workspace :** `E:\EduNova-adr-implementation`  
**Branche :** `codex/adr-002-003-004-implementation`  
**HEAD :** `23baf6ec8cd4a2b5b513c68a9503ace74ce03665`  
**Verdict Phase 2G-B : `VALIDATION SOUS RÉSERVE`**

Le workflow principal est implémenté et les contrôles ciblés passent. Il n’est pas déclaré opérationnel sans réserve : la matrice obligatoire n’est pas entièrement démontrée et il manque un test E2E navigateur ainsi qu’un essai sur un PostgreSQL jetable.

## Critères d’acceptation

| # | Critère | État | Preuve ou réserve |
|---|---|---|---|
| 1 | Modèle candidat distinct du modèle élève | PASS | Tables et entités séparées; la candidature reste liée à l’élève uniquement par les résultats de conversion. |
| 2 | Transitions conformes | PARTIAL | Domaine vérifie le parcours soumission/examen/complément/décision, motif de refus et transitions invalides. Annulation et expiration ne sont pas couvertes de bout en bout par HTTP. |
| 3 | SECRETARIAT canonique | PASS | Enum, permissions, invitation du personnel et accès d’API exercés par le test intégré. |
| 4 | Décision protégée côté API | PARTIAL | Le secrétariat reçoit `403` sur acceptation/refus/conversion; les huit rôles sont vérifiés sur la lecture de politique. Les endpoints de décision ne sont pas tous sollicités directement par chaque rôle. |
| 5 | Pièces privées et tenant-scopées | PASS | Chiffrement, absence de contenu dans la réponse, téléchargement autorisé, clé absente, signature invalide, taille excessive, remplacement et accès intertenant vérifiés. |
| 6 | Configuration maîtrisée | PASS | Champs, pièces, MIME, taille bornée, années/classes et délais configurables; option de candidature contrôlée par le serveur. |
| 7 | Décisions motivées et auditées | PARTIAL | Acceptation motivée et historique de conversion contrôlés. Le test HTTP de refus motivé et plusieurs transitions d’audit ne sont pas présents. |
| 8 | Conversion interdite si candidature non acceptée | PARTIAL | Le cas d’usage rejette les statuts incompatibles; le test HTTP ne tente pas encore la conversion d’un dossier en statut non accepté. |
| 9 | Conversion atomique et idempotente | PASS | Test de panne injectée au point d’écriture inscription : aucune création partielle; retry réussi; second appel sans duplication. |
| 10 | Doublons sans fusion hasardeuse | PARTIAL | Doublon candidature identique bloqué; nouvel élève exige confirmation et motif. Rapprochement avec un élève existant et ambiguïté de noms non testés en HTTP. |
| 11 | Sécurité et régression | PARTIAL | Tests ciblés réussis (voir commandes); cas exhaustifs de la matrice 2G-B8 manquants. |
| 12 | Changements antérieurs et données utilisateur intacts | PARTIAL | Aucun reset, nettoyage, commit, push ou migration persistante. Le worktree était déjà sale et certains fichiers d’intégration se chevauchaient avec des changements antérieurs; l’intégrité complète du diff antérieur ne peut donc pas être prouvée par un checkout propre. Les tests ont créé leurs bases avec `:memory:` et aucune base existante n’a été ouverte par cette phase. |

## Scénarios démontrés

Le test API intégré exerce : configuration d’une année/classe et de la politique, invitation SECRETARIAT, refus d’une date invalide, création et blocage d’un doublon, soumission, examen, demande/reprise de complément, refus d’une pièce mal signée, dépassement de taille, absence de clé, dépôt et téléchargement privé, demande/remplacement/vérification de pièce, préparation, refus de décision/conversion au secrétariat, contrôle de rôle, isolement intertenant, acceptation motivée, résolution explicite de l’identité, rollback lors d’une panne d’inscription, conversion complète, rejeu idempotent et audit.

Les tests de domaine couvrent la transition interdite, le chemin complément/décision, le motif de refus et l’expiration désactivée/activée. Le test de migration vérifie la conservation d’une invitation préexistante et l’acceptation/refus du rôle SECRETARIAT sur une base temporaire. Le test de schéma confirme la génération PostgreSQL du schéma 092 et la présence des objets d’admission.

**Scénarios non testés ou incomplets :** annulation et expiration HTTP, conflit concurrent de versions, échec d’affectation distinct de l’échec d’inscription, classe/année invalide et option incohérente, conversion refusée d’un statut non accepté, élève déjà existant et candidat ambigu, erreur de stockage/chiffrement, dépôt vide ou MIME incohérent, tentative intertenant d’upload, consultation parent, tous les endpoints sensibles pour chacun des huit rôles, E2E navigateur, mobile réel et essai PostgreSQL.

## Résultats techniques

Commandes exécutées depuis le workspace indiqué :

- `.venv\Scripts\python.exe -m pytest tests/unit/admissions/domain/test_admission_application.py tests/integration/test_admissions_http.py tests/unit/infrastructure/persistence/migrations/test_annual_promotion_outbox_migration.py tests/unit/infrastructure/persistence/test_postgresql_schema.py -q` — **9 passed**, 2 avertissements de dépréciation provenant de FastAPI/Starlette et de leurs dépendances de télémétrie/test.
- `npx tsc -b` (dans `frontend`) — **réussi**.
- `npx vite build` (dans `frontend`) — **réussi**, bundle de production généré.
- `npm run lint -- src/features/admissions/AdmissionsPage.tsx src/features/admissions/admission.service.ts` — **code 0**, deux avertissements `react(set-state-in-effect)` sur la synchronisation de la sélection/formulaires.
- `npm test -- AdmissionsPage.test.tsx` (dans `frontend`) — **1 fichier, 2 tests réussis**.
- `.venv\Scripts\ruff.exe check` sur les modules d’admission, les repositories/API touchés et leurs tests — **réussi** après correction des imports inutilisés.

Mypy n’a pas été lancé. Aucun test complet du dépôt n’a été lancé. Aucun test de navigateur E2E n’a été exécuté. La migration PostgreSQL réelle n’a pas été appliquée, même à un serveur temporaire; seul le schéma généré est vérifié. Ces absences ne sont pas présentées comme des succès.

## Risques et anomalies restantes

1. **Validation opérationnelle incomplète** : compléter les scénarios marqués PARTIAL avant de déclarer l’admission prête pour une école en production.
2. **PostgreSQL** : exécuter l’évolution 091→092 sur une instance jetable avec un jeu synthétique, puis valider contraintes, transaction, chiffrement et redémarrage. Aucun essai sur une base utilisateur.
3. **E2E et accessibilité** : tester clavier, petits écrans, erreurs API et parcours secrétaire/direction dans un navigateur réel; deux tests de composant ne remplacent pas cet essai.
4. **Expiration** : la règle est configurable, mais aucun travail planifié ne la déclenche. L’écran indique que l’action est manuelle.
5. **Intégrations** : notification, e-mail, SMS, paiement et portail de candidature public ne sont pas fournis. Aucun service n’est simulé ou annoncé comme connecté.
6. **Avertissements** : deux avertissements React subsistent au lint ciblé; deux dépréciations de dépendances apparaissent pendant pytest.

## État Git et protection des données

La branche et le HEAD sont restés sur `codex/adr-002-003-004-implementation` et `23baf6ec8cd4a2b5b513c68a9503ace74ce03665`. Le worktree comporte encore un grand nombre de modifications suivies et non suivies présentes avant cette mission, auxquelles s’ajoutent les fichiers Phase 2G-B. Aucune modification n’a été indexée pour commit; aucun commit, push, rebase, fusion, reset ou suppression de fichier préexistant n’a été fait. Le `uv.lock` temporaire créé pour installer l’environnement de test a été retiré après vérification qu’il n’était pas suivi; `.venv` reste ignoré par Git.

Les tests utilisent `ApplicationContainer(database_path=":memory:")` ou une connexion SQLite temporaire. `npx`/Vite a construit le frontend sans appeler d’API métier. Aucune migration n’a été lancée sur une base persistante; aucun processus PostgreSQL/Python n’a été arrêté.

**Aucune Phase 2G-C n’a été commencée.** Le dépôt est laissé en attente de validation CTO avant toute suite.

