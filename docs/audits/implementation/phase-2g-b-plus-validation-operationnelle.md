# EduNova — Phase 2G-B+ : validation opérationnelle

**Date :** 24 décembre 2026  
**Branche :** `codex/adr-002-003-004-implementation`  
**HEAD contrôlé :** `23baf6ec8cd4a2b5b513c68a9503ace74ce03665`  
**Périmètre :** admissions, SECRETARIAT / DIRECTION, PostgreSQL jetable, isolation et persistance.

## Décision CTO

**PASS WITH CONDITIONS** — le cycle admissions demandé a passé les tests PostgreSQL, les régressions ciblées et deux scénarios Playwright Chromium. Une anomalie d’accessibilité du guide de première connexion reste à corriger séparément : son bouton « Passer » est recouvert par la zone mise en évidence; la touche Échap ferme le guide. Aucun correctif applicatif n’a été appliqué.

Cette décision valide uniquement le périmètre Phase 2G-B+. Elle ne constitue pas une validation complète de l’ERP ni de tous les modules.

## État protégé du dépôt

- Branche et HEAD identiques à l’inspection initiale; `main` n’a pas été consultée ni modifiée.
- Les **62 fichiers suivis déjà modifiés** restent modifiés; aucun n’a été édité ou remis à zéro dans ce travail.
- Aucun fichier indexé, commit ou push.
- Les fichiers non suivis préexistants ont été conservés. Deux livrables locaux ont été ajoutés : ce rapport et `frontend/tests/e2e/admissions-bplus.spec.ts`.
- Aucun code applicatif, schéma persistant ou base utilisateur n’a été modifié.

## Environnement d’exécution

| Élément | Environnement et vérification |
| --- | --- |
| API de l’E2E | Uvicorn sur `127.0.0.1:8031`, démarré pour cette validation puis arrêté |
| Interface de l’E2E | Vite sur `127.0.0.1:5178`, démarré pour cette validation puis arrêté |
| PostgreSQL | Cluster PostgreSQL 17 jetable, `127.0.0.1:55433`, base `edunova_bplus_e2e`, rôle `edunova_bplus`, schéma 092 |
| Instances préexistantes | Ports 5432 et 5433 encore détenus par leurs PID initiaux 6840 et 6388; aucun arrêt ni accès applicatif effectué |
| Répertoire temporaire | Conservé. Le cluster temporaire a été arrêté proprement; son répertoire et ses données de test n’ont pas été supprimés |

Après les tests, une lecture de contrôle sur la seule base jetable a retourné `schema=092`, 24 candidatures, 4 tenants, 110 événements d’audit et 7 documents. Ces volumes incluent les exécutions de test répétées et ne concernent aucune base d’établissement.

## Preuves et résultats

### PostgreSQL réel — tests d’intégration API

Commande réellement exécutée :

```powershell
$env:EDUNOVA_TEST_POSTGRES_URL='postgresql://edunova_bplus@127.0.0.1:55433/edunova_bplus_e2e'
.\.venv\Scripts\python.exe -m pytest tests/integration/test_admissions_postgresql.py -q
```

**Résultat : 3 passed, 2 warnings, 26.95 s.** Il s’agit de tests d’intégration avec PostgreSQL réel via le client HTTP FastAPI `TestClient`; ce ne sont pas des tests navigateur.

| Test | Assertions vérifiées |
| --- | --- |
| `test_postgresql_admission_document_conversion_and_restart` | Admission et pièce PDF; téléchargement du contenu; revue, acceptation, confirmation d’identité et conversion. Vérifie une ligne élève, inscription et affectation dans le tenant, l’événement `CONVERTED`, puis la lecture des données et de l’historique après fermeture et recréation du conteneur applicatif. La recréation de conteneur n’est pas un redémarrage de processus OS. |
| `test_postgresql_refusal_cancel_tenant_isolation_and_eight_roles` | Soumission incomplète rejetée; complément; refus et annulation non convertibles; accès inter-tenant en 404, y compris au téléchargement d’une pièce; matrice lecture des huit rôles (`ADMIN`, `DIRECTION`, `SECRETARIAT` autorisés, cinq autres refusés); jeton expiré en 401 sans divulgation du secret JWT. |
| `test_postgresql_concurrent_conversion_is_idempotent` | Deux conversions concurrentes donnent une réponse 200 chacune, avec une seule conversion initiale et une réponse déjà-convertie; une ligne élève/inscription/affectation, un audit `CONVERTED`, aucune affectation orpheline et une nouvelle tentative idempotente. |

Le fichier ajouté est limité à une base de boucle locale dont le nom commence par `edunova_bplus`; il refuse explicitement les ports 5432/5433. Ruff passe sur ce fichier.

### Parcours navigateur réel — Playwright / Chromium

Commande exécutée depuis `frontend` :

```powershell
npm.cmd run test:e2e -- tests/e2e/admissions-bplus.spec.ts --output <répertoire-temporaire>
```

**Résultat final : 2 passed, 49.8 s.** Chromium headless a utilisé le frontend Vite, l’API Uvicorn et la base PostgreSQL jetable ci-dessus. Les appels API directs présents dans le scénario sont distingués des actions d’interface ci-dessous.

1. `ADMIN` configure les règles d’admission. `SECRETARIAT` crée et transmet un dossier, dépose puis vérifie un document, démarre l’examen et prépare le dossier. `DIRECTION` accepte, confirme la création d’un nouvel élève et convertit. L’API retourne les identifiants élève / inscription / affectation; le navigateur recharge la page et retrouve l’état `CONVERTED`. Aucun `pageerror` ni `console.error` observé sur ce parcours.
2. Le navigateur vérifie le complément et la reprise, le refus et l’annulation. Les tentatives de conversion d’un dossier refusé ou annulé renvoient 409. Une version obsolète renvoie 409. `TEACHER` reçoit l’écran d’accès non autorisé; l’API renvoie 403. Un administrateur d’un autre tenant reçoit 404 pour le dossier et ne voit pas la candidature. Une réponse 503 injectée par `page.route` (simulation Playwright, sans arrêt du serveur) affiche une alerte visible.

Le test ne prétend pas couvrir tous les parcours navigateur de l’ERP. Les contrôles API relatifs au tenant et aux rôles sont également vérifiés par le test PostgreSQL décrit plus haut.

### Régressions ciblées

Commande Python réellement exécutée :

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tests/integration/test_admissions_http.py `
  tests/integration/test_admissions_validation_matrix.py `
  tests/unit/admissions/domain/test_admission_application.py `
  tests/unit/infrastructure/persistence/migrations/test_migration_092_upgrade_restart.py `
  tests/unit/infrastructure/persistence/migrations/test_annual_promotion_outbox_migration.py `
  tests/unit/infrastructure/persistence/test_postgresql_schema.py -q
```

**Résultat : 19 passed, 2 warnings, 68.59 s.** Les warnings concernent la dépréciation OpenTelemetry et `httpx` avec `starlette.testclient`; aucun échec.

| Contrôle | Commande | Résultat |
| --- | --- | --- |
| Tests du composant Admissions | `npm.cmd run test -- src/features/admissions/AdmissionsPage.test.tsx` | 1 fichier, 3 tests passés |
| Lint Playwright | `npm.cmd run lint -- tests/e2e/admissions-bplus.spec.ts` | PASS |
| Types TypeScript du test E2E | `npm.cmd exec tsc -- --ignoreConfig --noEmit --target ES2023 --lib ES2023,DOM --module esnext --moduleResolution bundler --skipLibCheck --types node --allowImportingTsExtensions --verbatimModuleSyntax tests/e2e/admissions-bplus.spec.ts` | PASS |
| Ruff du test PostgreSQL | `.\.venv\Scripts\ruff.exe check tests/integration/test_admissions_postgresql.py` | PASS |

La validation antérieure de la migration synthétique PostgreSQL 091 → 092 et du schéma frais 092 est conservée comme preuve acquise; elle n’a pas été rejouée sur une base préexistante. Le test de migration 092 est aussi inclus dans les 19 régressions ci-dessus.

## Défaut constaté et limites

### Guide de première connexion — accessibilité du bouton

Le test Chromium a constaté que le contenu mis en évidence par `FirstRunTour` intercepte le clic sur « Passer ». La fermeture par Échap fonctionne et a permis de poursuivre l’E2E. Le problème est dans la superposition du guide, pas dans le workflow admissions. Il n’a pas été corrigé, car ce travail n’autorise pas de modification applicative. À traiter dans une mission corrective distincte avant de considérer le guide utilisable à la souris.

Vite a aussi émis un avertissement de développement `No HydrateFallback element provided to render during initial hydration`. Il n’a pas bloqué l’E2E et n’a produit aucun `console.error` sur le parcours nominal; aucune modification n’a été faite.

La validation confirme les flux admissions testés, pas l’ensemble des écritures de chaque rôle dans les autres modules, ni un audit cryptographique complet du stockage, ni les intégrations externes de l’ERP.

## Livrables et changements de cette validation

- Rapport : `docs/audits/implementation/phase-2g-b-plus-validation-operationnelle.md`.
- Test navigateur : `frontend/tests/e2e/admissions-bplus.spec.ts`.
- Aucun fichier applicatif suivi modifié par cette validation. Aucun correctif du guide n’a été appliqué.
- Aucun commit ni push.

**Verdict final : PASS WITH CONDITIONS.** Le périmètre admissions Phase 2G-B+ est validé par les preuves listées. La condition restante est le correctif séparé du bouton « Passer » du guide de première connexion; aucune décision ni implémentation du Lot C n’est engagée par ce rapport.
