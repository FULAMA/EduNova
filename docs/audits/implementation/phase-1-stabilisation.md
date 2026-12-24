# EduNova — rapport de stabilisation, phase 1

**Périmètre :** stabilisation technique uniquement  
**Branche :** `codex/adr-002-003-004-implementation`  
**HEAD de référence :** `23baf6e`  
**Base de données :** tests sur fixtures SQLite isolées/en mémoire; aucune URL PostgreSQL n’était configurée et aucune base utilisateur n’a été utilisée.

## Verdict de phase

Les corrections des cinq échecs backend et des quatre échecs frontend initiaux sont implémentées. Les critères de validation de la phase 1 sont satisfaits : suite backend complète verte, tests frontend et build réussis, Ruff et Mypy sans erreur, et risque Pillow restant documenté avec sa portée.

La phase 1 est terminée. La phase 2 n’a pas commencé.

## Corrections réalisées

### Contrats backend et fixtures

- Le faux use case HTTP de promotion accepte maintenant le paramètre `target_option_id` du contrat appelé par la route et vérifie les identifiants transmis, y compris l’établissement et l’acteur authentifiés. La signature publique du use case de production n’a pas été modifiée.
- La fixture du dépôt de résultats scolaires contient les colonnes `correlation_id`, `causation_id` et `actor_id`, les états et contraintes de l’outbox de la migration 091, et une table `tenants` pour sa clé étrangère. Le test de rollback continue de vérifier l’atomicité.
- Le calcul de tableau de bord, les options de calendrier annuel et les types des dossiers élèves ont été clarifiés pour Mypy. Les champs de date d’import restent des dates validées.
- Les routes de révocation et de lecture de notification renvoient leur statut après avoir appelé les dépôts qui retournent `None`.
- Les valeurs reçues des résumés inter-modules sont maintenant vérifiées avant conversion numérique. Les contrats du tableau de bord sont décrits par un protocole local, sans dépendance directe aux DTO d’un autre module.
- Les tailles de police PDF sont entières, conformément aux types déclarés par FPDF; elles sont arrondies au point supérieur le plus proche pour conserver une lisibilité équivalente.
- La contrainte `cryptography` est passée de `>=44,<47` à `>=50,<52`; l’environnement de vérification utilise `51.0.1`.

### Frontend et routeur

- Les attentes des tests de navigation incluent désormais « Notes et évaluations » et la route `/app/academic-results`, déjà déclarées dans l’interface.
- Les modules de routes chargés à la demande déclarent un `HydrateFallback` accessible, avec un statut « Chargement de la page… ».
- Un test charge la page de connexion et vérifie que l’avertissement React Router relatif à l’absence de `HydrateFallback` n’apparaît pas.

## Preuves de validation

| Contrôle | Résultat |
| --- | --- |
| Tests backend initiaux | 1 982 passés, 5 échoués; causes corrigées : contrat du faux use case de promotion et fixture obsolète de l’outbox |
| Tests backend ciblés après correction (promotion, dépôt, cohérence métier, import, rendu PDF) | 42 passés |
| Suite backend complète | 1 987 passés, 2 avertissements, en 1 370,02 s |
| Vérification finale du contrat de promotion et du dépôt avec la fixture contrainte | 24 passés, 2 avertissements, en 96,67 s |
| Tests frontend complets | 353 passés, 77 fichiers |
| Build frontend (`npm run build`) | Réussi; TypeScript et Vite passent |
| Ruff (`ruff check src tests`) | Aucune erreur |
| Mypy (`mypy src`) | Aucune erreur; quatre notes informatives signalent des fonctions de dépôts mémoire non annotées dont les corps ne sont pas contrôlés par défaut |
| Bandit | 14 alertes Medium `B608` examinées; aucune alerte High ni Low restante |
| pip-audit après mise à jour | Une vulnérabilité Pillow restante; aucune vulnérabilité cryptography restante |

Au départ, les tests frontend donnaient 347 réussites et quatre échecs (351 tests). Les deux tests ajoutés pour le chargement des routes portent le total final à 353 réussites.

Le scan Ruff a aussi supprimé l’affectation inutilisée signalée dans `test_promotion_business_consistency.py`. Le lint frontend `oxlint` termine avec le code 0 et signale 29 avertissements préexistants concernant des effets React, une dépendance de hook et des exports Fast Refresh; ils ne concernent pas le routeur.

## Revue des alertes Bandit

Les 14 alertes restantes sont toutes `B608`, déclenchées par des chaînes SQL construites à partir de morceaux internes. Les valeurs sont liées séparément avec des paramètres SQLite; aucun fragment SQL arbitraire provenant d’une requête utilisateur n’a été identifié.

| Fichier et lignes | Justification vérifiée |
| --- | --- |
| `src/billing/infrastructure/sqlite_repository.py:42,47` | Nombre de marqueurs `?` généré depuis un lot d’identifiants; les identifiants sont liés en paramètres. |
| `src/billing/infrastructure/sqlite_repository.py:1038` | Clauses de filtre définies dans le code et valeurs séparées dans `params`. |
| `src/infrastructure/events/sqlite_outbox_dispatcher.py:88` | Les événements viennent de l’allowlist du dispatcher; seuls les marqueurs sont générés dynamiquement. |
| `src/infrastructure/persistence/migrations/versions/migration_091_annual_promotion_and_outbox_states.py:45` | `_OUTBOX_COLUMNS` est une constante statique de migration. |
| `src/infrastructure/repositories/sqlite_staff_hr_repository.py:215` | Nom de table choisi dans une map fixe `CLASS`/`SUBJECT`; tenant et identifiant sont des paramètres liés. |
| `src/infrastructure/repositories/sqlite_student_academic_record_repository.py:439` | Marqueurs générés depuis une liste d’identifiants d’évaluations, tous passés séparément. |
| `src/infrastructure/repositories/sqlite_student_repository.py:85,181,214,245` | Noms de champs provenant de `PERSONAL_DETAIL_FIELDS`, dérivés des champs de la dataclass; données passées en paramètres. |
| `src/intelligence_platform/application/custom_modules.py:217` | Requête sélectionnée dans une map fixe de cibles autorisées; tenant, texte de recherche et limite sont liés. |
| `src/presentation/api/routes/platform_control.py:323,337` | Fragments `WHERE` fixes; statut validé par le schéma et tenant fourni comme paramètre UUID. |

L’alerte Bandit `B105` sur `GOOGLE_TOKEN_URL` a été vérifiée séparément : la valeur est l’URL publique OAuth de Google, pas un secret. Le code porte une suppression ciblée `nosec B105` et un commentaire explicatif; aucune autre suppression Bandit n’a été ajoutée.

## Dépendances et risque résiduel

`pip-audit` signalait initialement huit vulnérabilités sur `cryptography 46.0.7` et `Pillow 13.0.0`. Après passage à `cryptography 51.0.1`, l’audit n’en signale plus qu’une : `CVE-2026-137940` dans Pillow 13.0.0. L’avis décrit un crash si une application applique `ImageMath` avec division ou modulo à certaines données d’image non fiables; il est classé Moderate (CVSS 5.7) dans la [fiche GitHub Advisory](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). `pip-audit` ne fournit pas de version correctrice et l’index disponible ne résout pas de version Pillow supérieure à 13.0.0; l’[historique officiel des versions Pillow](https://pillow.readthedocs.io/en/stable/releasenotes/index.html) liste 13.0.0 comme dernière version publiée.

Dans le code EduNova, Pillow est utilisé uniquement par `src/infrastructure/rendering/pdf_branding.py` pour ouvrir un logo, le convertir en RGB et l’enregistrer. Aucune utilisation de `PIL.ImageMath` ou d’opération ImageMath n’a été trouvée dans `src`. Le déclencheur décrit par l’avis n’est donc pas présent dans le chemin d’utilisation actuel. L’alerte dépendance reste néanmoins ouverte jusqu’à publication d’une version corrigée.

Les tests backend émettent deux avertissements de dépréciation venant de FastAPI/Starlette et de l’usage de `httpx` avec `TestClient`; ils ne bloquent pas les tests.

## Fichiers modifiés

- Dépendance : `pyproject.toml`.
- Backend : tableau de bord scolaire, revue annuelle, import et mise à jour des élèves, types de détails personnels, client IA, génération de PDF, dépôt de structure, service Google Classroom, outils métier en lecture seule et routes Billing, HR, Intelligence, Permissions, Secretariat et Students.
- Frontend : déclaration et test des routes, attentes de navigation Sidebar.
- Tests : contrat HTTP de promotion, fixture de dépôt SQLite, test de cohérence promotion.

## Protection du workspace

Aucune base de données n’a été modifiée, aucune migration n’a été exécutée sur une base persistante, aucun commit/push/merge/rebase n’a été fait. La phase 2 attend la clôture de ce rapport.
