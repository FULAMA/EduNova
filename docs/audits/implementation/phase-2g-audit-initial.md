# EduNova — Phase 2G-A : audit initial des workflows scolaires

**Date de l’audit :** 18 décembre 2026  
**Workspace vérifié :** `E:\EduNova-adr-implementation`  
**Branche :** `codex/adr-002-003-004-implementation`  
**HEAD :** `23baf6ec8cd4a2b5b513c68a9503ace74ce03665` (`23baf6e`)  
**Mode :** lecture seule; aucune simulation nouvelle ni aucun test exécuté pendant cette sous-phase.

## Verdict initial

Le dépôt démontre un noyau scolaire utilisable pour l’inscription annuelle, la décision annuelle et la promotion individuelle. Il ne démontre pas encore le cycle complet demandé : il n’existe pas de dossier de candidature distinct, de redoublement explicite, de promotion en lot ni de réception de transfert par un autre établissement. Les corrections après clôture et la couverture RBAC restent partielles.

**La Phase 2G-A est un audit, pas une validation d’aptitude à la production.** Les indications `OPERATIONAL` ci-dessous qualifient un flux limité démontré par le code et les preuves de tests antérieures; elles ne signifient pas que le cycle scolaire complet est opérationnel.

## 1. Protection du workspace et portée des preuves

### État observé

- Le chemin réel est celui indiqué dans l’en-tête; la branche et le HEAD correspondent à la référence donnée dans la mission.
- `git status --short --branch` montre **44 fichiers suivis modifiés**, **17 fichiers non suivis**, aucun fichier indexé pour commit, et aucune avance ou divergence de branche affichée.
- Les changements préexistants touchent l’API, les use cases académiques et financiers, le portail élève, les tests et des rapports d’audit. Ils incluent entre autres `src/academic/application/use_cases/apply_student_promotion.py`, `src/infrastructure/repositories/sqlite_enrollment_repository.py`, plusieurs routes API et des tests. Ils sont laissés intacts.
- Les neuf rapports d’audit Phase 1/2 déjà présents sont eux-mêmes non suivis. Le présent rapport est un nouveau fichier non suivi; après sa création, le dépôt comporte donc **18 fichiers non suivis**.
- Aucune migration n’apparaît dans les changements suivis ou non suivis. La dernière migration existante repérée est `src/infrastructure/persistence/migrations/versions/migration_091_annual_promotion_and_outbox_states.py`. Aucune migration n’a été exécutée.
- Les fichiers de configuration réels `.env`, `.env.local`, `frontend/.env` et `frontend/.env.local` n’ont pas été trouvés; seuls `.env.example` et `frontend/.env.example` ont été repérés. Aucun fichier de clé ou de certificat n’apparaît dans les chemins sensibles recherchés. Aucun secret n’a été lu ou modifié.
- Des fichiers de base existent déjà, notamment `edunova/audit.sqlite3` et des bases sous `.pytest-work`/`.mypy_cache`. Leur contenu n’a pas été ouvert ni changé.
- L’inventaire des processus montre 17 processus `postgres` et 3 processus `python`. Leurs chemins de commande ne sont pas accessibles dans ce contexte et aucun outil de recherche des fichiers ouverts n’a été trouvé. Il est donc impossible d’établir lesquels utilisent précisément une base du workspace. Aucun processus n’a été arrêté.

### Limites de vérification

L’audit est fondé sur le code courant et les rapports déjà présents. Aucun test, serveur, migration, écriture de base ou scénario de simulation n’a été lancé pendant la Phase 2G-A. Le rapport Phase 2F rapporte antérieurement **170 tests backend réussis, 4 avertissements, 0 échec en 420,57 s**; ce résultat n’a pas été reproduit ici et ne couvre pas les workflows Phase 2G manquants.

## 2. Cartographie technique et fonctionnelle

Les états utilisés ci-dessous sont ceux de la mission : `OPERATIONAL`, `PARTIAL`, `SIMULATED`, `NOT_CONFIGURED`, `BROKEN`, `NOT_TESTED`. Quand aucun workflow n’a été trouvé, le statut reste `NOT_TESTED` et l’absence est dite explicitement.

| Domaine | Implémentation et règle réellement appliquée | Autorisations, données et transactions | Preuves antérieures et état |
|---|---|---|---|
| Candidat et candidature | Aucune entité, route, page ou commande de candidature distincte n’a été trouvée dans `src/` et `frontend/src/`. | Aucun cycle de pièces, de vérification, de demande de complément, de décision d’admission ou d’expiration. | Pas de test de candidature. **NOT_TESTED — aucune implémentation trouvée.** |
| Création du dossier élève | `POST /students` → `CreateStudent`; la recherche de doublons par nom signale des candidats possibles. Le numéro d’inscription en doublon dans le même tenant est un conflit; un même nom n’est qu’un avertissement. | Les use cases reçoivent le tenant du contexte serveur. `GET /students` et `GET /students/{id}` ont des gardes fondées sur les rôles finance, à examiner pour l’accès aux données personnelles. | `tests/integration/test_students_http.py`, `test_student_registration_number_http.py`. **PARTIAL** au regard d’un processus d’admission complet. |
| Admission et inscription annuelle directe | `EnrollmentsPage.tsx`, `POST /enrollments`, `EnrollStudent.execute` : un élève déjà créé est rattaché à une année active, une classe active et, si nécessaire, une option active. La route n’exige aucune candidature acceptée. | Route réservée à ADMIN/DIRECTION. Le repository écrit l’inscription et l’affectation active dans une transaction SQLite. | `tests/integration/test_sqlite_enrollment_repository.py`, `test_school_years_assignments_http.py`. L’inscription directe est démontrée; l’admission préalable ne l’est pas. **PARTIAL.** |
| Pièces justificatives | `student_documents.py` et `SQLiteStudentDocumentRepository` gèrent des documents d’un élève existant; taille maximale 5 Mo, contrôle de type/signature et accès tenant. Les routes sont ADMIN/DIRECTION. | Les pièces sont rattachées à un dossier élève; elles ne peuvent pas servir à instruire une candidature avant la création de l’élève. Le comportement fail-closed si la clé de chiffrement manque est couvert dans les tests existants. | Tests de documents et rapports Phase 2 antérieurs. **PARTIAL** pour l’admission, car l’objet candidat manque. |
| Année scolaire et classes | `AcademicYear` porte les états DRAFT/ACTIVE/CLOSED; la transition de clôture exige que toutes les périodes soient closes. Une année close ne se rouvre pas. `AcademicClass` ne porte que l’identifiant, le tenant, le nom et l’état actif. | Les routes des années et structures sont ADMIN/DIRECTION. Les commandes vérifient l’appartenance tenant. Aucune capacité maximale n’est modélisée dans la classe. | `academic_years.py`, `academic_class.py`, `ChangeAcademicYearStatus`; tests d’années et d’affectations. Cycle simple **OPERATIONAL**; capacité et réouverture absentes, donc domaine global **PARTIAL**. |
| Dossiers académiques, notes et périodes | Les dossiers de période sont versionnés et peuvent être validés; les règles et snapshots métier sont présents. La couverture du parcours varie selon les actions et le rôle. | Les mutations administratives consultées sont ADMIN/DIRECTION; les repositories sont tenant-scopés. Les corrections de dossier exigent un motif et une version attendue. | `phase-2f-validation-e2e.md` et tests notes/délibération. **PARTIAL** pour la cohérence post-clôture de bout en bout. |
| Décision annuelle | `ManageAnnualReviews.prepare/validate` enregistre une décision parmi ADMITTED, CONDITIONAL, FAILED. La source doit être une année close, toutes les périodes du calendrier closes et tous les dossiers de période validés. Le service mémorise les versions sources et refuse la validation ou l’usage si elles ont changé. | `POST /annual-reviews` et `/{id}/validate`, ADMIN/DIRECTION. Motif obligatoire. La décision est saisie par un humain; le code n’en calcule pas le résultat à partir des notes. Aucun contrôle de séparation entre préparateur et validateur n’est visible dans le use case. | `test_annual_reviews_http.py`. Le flux manuel de décision annuelle est **OPERATIONAL**; l’automatisation des règles et le contrôle à deux personnes restent à arbitrer. |
| Promotion individuelle | `POST /student-assignments/promote` → `ApplyStudentPromotion` exige une décision annuelle validée ADMITTED, l’inscription source cohérente, une année cible ACTIVE plus tardive, une classe active et une option valide si requise. La transaction ferme la source et crée l’inscription/l’affectation cible; un rejeu identique est couvert par les tests. | ADMIN/DIRECTION; tenant transmis par `TenantContext`. Pas de capacité maximale ni de règle imposant l’année immédiatement suivante. | `test_annual_reviews_http.py`, `test_student_promotion_http_isolated.py`, `test_school_cycle_e2e_isolated.py`. **OPERATIONAL** pour la promotion individuelle conforme à ces préconditions. |
| Redoublement | Les décisions annuelles n’ont que ADMITTED, CONDITIONAL et FAILED. La commande de promotion n’accepte que ADMITTED; aucun workflow distinct de répétition d’année, aucun endpoint et aucune commande de redoublement n’ont été trouvés. | Aucune création cohérente d’une nouvelle inscription de répétition ni politique de classe cible identifiée. | Aucun test de redoublement. **NOT_TESTED — aucune implémentation trouvée.** Le refus de promotion après FAILED n’est pas un redoublement. |
| Promotion en lot | Aucune route, commande, entité de lot, tâche de fond ou interface de promotion groupée n’a été trouvée. | Pas d’aperçu, d’instantané, de résultats par élève, d’idempotence du lot, de reprise ni d’état partiel. | Aucun test de lot. **NOT_TESTED — aucune implémentation trouvée.** |
| Transfert interne | `POST /enrollments/{id}/transfer` peut changer la classe/option dans le même tenant et conserver la provenance; le repository coordonne la clôture et la nouvelle affectation. | ADMIN/DIRECTION; opération atomique pour le flux interne couvert. | `test_sqlite_enrollment_repository.py`, `test_fifty_decisions_lifecycles_http.py`. **OPERATIONAL** pour le changement interne précis testé. |
| Sortie vers établissement externe | La même commande accepte un `external_destination` texte et clôt l’inscription/affectation source comme transférée avec provenance. Aucun établissement cible ne confirme la réception; aucun paquet académique n’est échangé. | Le traitement est côté établissement source; il ne prouve ni identité du destinataire, ni consentement, ni transfert tenant-à-tenant. | Rapports Phase 2E/2F et tests de sortie source. **PARTIAL**; le transfert interétablissements de bout en bout n’est pas démontré. |
| Correction après validation/clôture | `CorrectAcademicRecord` exige un motif et la version attendue; modifier les dossiers sources rend une décision annuelle préparée/validée incompatible avec ses versions. `CorrectReportCard` publie une nouvelle version liée au bulletin antérieur, à partir d’une délibération. | Routes de correction ADMIN/DIRECTION. La route de correction bulletin ne reçoit pas de motif dédié; aucune procédure unique post-clôture ne coordonne correction, nouvelle délibération, republication et information des destinataires. | Tests de correction et de bulletin existants. **PARTIAL**. |
| Historique et audit | Les états d’inscription/affectation, versions de dossiers et bulletins antérieurs laissent des traces ou relations de version dans les repositories concernés. | Les journaux ne constituent pas une preuve complète de l’identité de l’établissement destinataire ni d’une notification réellement délivrée. | Plusieurs tests transactionnels existent; traçabilité de cycle complet non vérifiée. **PARTIAL**. |
| Notification d’admission/transfert | Les rapports Phase 2C/2F indiquent que la délivrance email/SMS n’est pas branchée et que des notifications restent simulées ou locales. | Pas de preuve d’une notification externe délivrée pour les processus Phase 2G. | **NOT_CONFIGURED** pour la délivrance externe du parcours candidat/transfert. |
| RBAC et frontières tenant | `get_tenant_context` lit `tenant_id` du jeton d’accès, puis exige un tenant et un membership actifs. `require_role` vérifie ensuite le rôle du membership dans ce tenant. | Plusieurs routes critiques sont explicitement ADMIN/DIRECTION; l’accès parent/élève est lié aux profils propres dans les parcours dédiés. Les essais existants couvrent certaines opérations multi-tenant, pas toutes les routes et fichiers demandés par 2G-G. | `auth.py`, tests isolés de promotion et tests API. **PARTIAL** en attendant une matrice complète route × rôle × tenant. |

## 3. Parcours métier reconstitués

### A. Parcours scolaire actuel démontré

Le test synthétique `tests/integration/test_school_cycle_e2e_isolated.py` part d’un élève déjà enregistré et couvre une inscription, une affectation, des opérations académiques, une décision annuelle puis une promotion individuelle. Le repository de l’inscription garantit ensemble l’écriture de l’inscription et de l’affectation. La décision annuelle requiert des périodes closes et des dossiers validés; la promotion requiert une décision ADMITTED et crée l’affectation cible dans une transaction.

Ce parcours ne commence pas par une candidature et ne démontre pas de redoublement, de lot, de réception par un tenant externe, ni de notification délivrée. Le rapport Phase 2F cite 170 tests réussis, mais aucun test Phase 2G-A n’a été lancé ici.

### B. Transitions et conséquences non démontrées

| Transition | Comportement actuel | Conséquence / lacune |
|---|---|---|
| Candidature → examen de pièces | Aucune candidature trouvée. | Impossible d’isoler le candidat, de demander une pièce manquante ou de conserver cette décision avant création d’un élève. |
| Acceptation → inscription | L’inscription directe prend un `student_id` existant; elle ne vérifie pas une décision d’acceptation. | Une conversion idempotente protégée par décision d’admission n’est pas démontrée. |
| Décision FAILED/CONDITIONAL → nouvelle année | La promotion refuse toute décision autre que ADMITTED. | Aucun workflow ne choisit la répétition, la condition ou une autre orientation. |
| Promotion d’une cohorte | L’API traite une seule affectation. | Pas de prévision, de résultat individualisé, de reprise sûre ou de rapport de lot. |
| Sortie → établissement destinataire | Destination stockée en texte et inscription source clôturée. | Pas d’accusé de réception, d’import, de rapprochement d’identité ni de continuité côté destinataire. |
| Correction après clôture → décision et bulletin | Les dossiers sources sont versionnés; le bulletin peut être remplacé par une nouvelle version liée. | La route bulletin n’exige pas de motif de correction dédié et la séquence complète n’est pas orchestrée. |

## 4. Matrice des rôles

La matrice distingue les droits effectivement observés des responsabilités proposées. **Les colonnes “droits actuels” s’appuient sur les gardes API examinées; un droit absent pour un workflow inexistant ne prouve pas un refus RBAC complet.**

| Profil | Droits actuels observés | Responsabilité cible à confirmer |
|---|---|---|
| Administrateur | Peut administrer les années, inscriptions, décisions annuelles, promotions et corrections; accès administratif aux pièces élève. | Administrer l’établissement et configurer les rôles; confirmer s’il peut seul accepter/refuser, exécuter les lots et autoriser les corrections post-clôture. |
| Direction | Accès aux opérations scolaires critiques citées, dont décision annuelle et promotion individuelle. | Examiner/valider les admissions, arbitrer les cas d’exception, approuver redoublement, lot, transfert et correction. |
| Secrétariat | `MembershipRole` ne contient pas `SECRETARIAT`. Des permissions `secretariat.*` et des routes de demandes de documents existent, mais ne constituent pas un rôle canonique de candidature. | Créer les candidatures, vérifier les pièces et demander des compléments; décision d’admission à réserver à une autorité distincte, si l’école confirme ce modèle. |
| Enseignant | Rôle canonique `PROF` (`TEACHER` est normalisé); aucun accès aux routes d’inscription, décision annuelle ou promotion auditées. | Accéder aux activités pédagogiques des élèves affectés; pas de mutation administrative de candidature ou progression, sauf règle explicitement validée. |
| Comptable | Inclus dans `FINANCE_ROLES` et `FINANCE_ENTRY_ROLES`; exclu des routes ADMIN/DIRECTION du cycle scolaire vérifié. | Données financières nécessaires seulement; pas de décision de candidature ou de progression. Revoir la visibilité des dossiers élèves liée à l’accès finance. |
| Caissier | Inclus dans `FINANCE_ROLES`, mais exclu de `FINANCE_ENTRY_ROLES`; exclu des routes ADMIN/DIRECTION du cycle scolaire vérifié. | Encaissement avec données minimales; ne pas hériter des permissions comptables ni des pouvoirs académiques. |
| Parent | Accès à des parcours parent liés à son enfant; aucune route de candidature parentale identifiée dans ce périmètre. | Consulter les demandes de son enfant et les décisions qui lui sont destinées, sans lire les dossiers d’autres familles. |
| Élève | Les routes bulletin côté élève filtrent par le profil élève lié; certaines routes exigent une inscription active. Aucun parcours de candidature propre n’a été trouvé. | Consulter son dossier, ses décisions et bulletins autorisés; aucune permission de décider ou de modifier la progression. |

### Matrice actuelle synthétique des routes sensibles

| Action | ADMIN | DIRECTION | SECRÉTARIAT | ENSEIGNANT | COMPTABLE | CAISSIER | PARENT | ÉLÈVE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Créer/consulter candidature, examiner pièces candidat, accepter/refuser, convertir candidature | Non implémenté | Non implémenté | Non implémenté | Non implémenté | Non implémenté | Non implémenté | Non implémenté | Non implémenté |
| Créer inscription directe (`POST /enrollments`) | Autorisé | Autorisé | Refusé par la garde actuelle | Refusé | Refusé | Refusé | Refusé | Refusé |
| Préparer/valider décision annuelle | Autorisé | Autorisé | Refusé par la garde actuelle | Refusé | Refusé | Refusé | Refusé | Refusé |
| Promotion individuelle | Autorisé | Autorisé | Refusé par la garde actuelle | Refusé | Refusé | Refusé | Refusé | Refusé |
| Redoublement / promotion en lot | Non implémenté | Non implémenté | Non implémenté | Non implémenté | Non implémenté | Non implémenté | Non implémenté | Non implémenté |
| Transfert d’inscription (`POST /enrollments/{id}/transfer`) | Autorisé | Autorisé | Refusé par la garde actuelle | Refusé | Refusé | Refusé | Refusé | Refusé |
| Corriger un dossier académique ou un bulletin | Autorisé | Autorisé | Refusé par les routes examinées | Refusé | Refusé | Refusé | Refusé | Refusé |
| Consulter bulletin | Accès admin par route dédiée | Accès admin par route dédiée | Non démontré | Non démontré | Non démontré | Non démontré | Route parent distincte à confirmer | Accès propre via route élève |
| Consulter la liste `GET /students` | Autorisé par `FINANCE_ROLES` | Autorisé par `FINANCE_ROLES` | Selon délégation non démontrée | Refusé par cette garde | Autorisé par `FINANCE_ROLES` | Autorisé par `FINANCE_ROLES` | Refusé par cette garde | Refusé par cette garde |

Pour `GET /students/{id}`, la route suit également une garde `require_finance_role()`. Le niveau de détail exposé à chaque profil finance doit être validé avec les tâches quotidiennes réelles, en particulier pour le caissier. Les résultats du tableau “non implémenté” décrivent l’état fonctionnel, pas un test négatif de chaque rôle.

## 5. Anomalies et risques classés

| Priorité | Risque / anomalie | Preuve et impact |
|---|---|---|
| **P0 — métier** | Aucun workflow de candidature distinct. | L’établissement ne peut pas gérer proprement les dossiers incomplets, les pièces avant inscription, les refus motivés ou une conversion contrôlée; l’inscription directe contourne une décision d’admission. |
| **P0 — métier** | Aucun redoublement explicite. | `FAILED`/`CONDITIONAL` bloquent la promotion, mais ne déterminent pas où et comment réinscrire l’élève. Risque d’impasse ou de contournement manuel. |
| **P0 — opérations** | Pas de promotion en lot. | Fin d’année, aucune vue prévisionnelle, exécution en cohorte, état partiel ou mécanisme de reprise pour plusieurs élèves. |
| **P1 — continuité** | Transfert externe incomplet. | Le départ peut être enregistré sans confirmation de l’établissement destinataire ni dossier transférable contrôlé. |
| **P1 — capacité** | Aucune capacité de classe dans `AcademicClass`. | Inscription et promotion ne peuvent pas refuser ou signaler une classe pleine par règle de domaine. |
| **P1 — contrôle** | Préparation et validation d’une décision annuelle par ADMIN/DIRECTION sans séparation des personnes visible. | Le use case conserve `created_by` et `validated_by` mais ne semble pas interdire le même acteur. À confirmer selon la politique de l’école. |
| **P1 — post-clôture** | Procédure de correction non unifiée. | Correction de dossier motivée/versionnée; correction bulletin sans motif dédié dans le contrat API; impacts sur décision, republication et destinataires à coordonner. |
| **P1 — données personnelles** | Accès aux résumés/dossiers élèves accordé aux rôles comptable et caissier via `FINANCE_ROLES`. | Peut être nécessaire aux encaissements, mais l’exposition et le besoin du caissier ne sont pas documentés par champ/action. |
| **P1 — gouvernance** | Aucun rôle canonique `SECRETARIAT`. | Les permissions dédiées du secrétariat ne règlent pas la question des droits d’admission. Les administrateurs risquent d’utiliser un rôle trop large ou une délégation mal comprise. |
| **P2 — capacité opérationnelle** | Notifications externes non configurées/délivrées dans les rapports précédents. | Un statut de candidature ou transfert ne peut pas être présenté comme notifié par email/SMS sans connecteur et preuve de délivrance. |
| **P2 — environnement local** | Processus Python/PostgreSQL présents, fichiers SQLite locaux existants, processus propriétaires non identifiables. | Impossible de certifier à partir de l’inventaire seul quel processus utilise une base. Aucun processus ni fichier n’a été touché. |
| **P2 — preuve** | Tests Phase 2G non exécutés. | Les scénarios d’admission, redoublement, lot, transfert entre tenants et RBAC complet restent sans résultat observé. |

## 6. Décisions métier à confirmer avant tout code

Les propositions ci-dessous sont des options de conception, pas des règles appliquées par EduNova.

### A. Candidature / admission

1. **Rôles :** faut-il ajouter un rôle canonique `SECRETARIAT`, ou conserver des permissions déléguées? Proposition : secrétariat crée le dossier, vérifie les pièces et demande les compléments; direction/admin ou comité décide.
2. **États :** proposition à valider : `DRAFT → RECEIVED → INCOMPLETE/READY_FOR_REVIEW → ACCEPTED/REFUSED`, avec `CANCELLED/EXPIRED`, puis conversion vers une inscription uniquement après acceptation.
3. Quels champs et pièces sont requis selon le niveau/cycle? Qui peut les rendre facultatifs et pour quelle durée?
4. Qui accepte/refuse? Le préparateur et le décideur doivent-ils être différents? Un refus doit-il toujours avoir un motif et être visible au parent/candidat?
5. Quelle règle de doublon appliquer entre candidatures, élèves existants, fratries et transferts? Que faire quand une candidature est acceptée mais que l’élève existe déjà?
6. Quel délai de réponse, de correction des pièces et d’expiration s’applique? Une candidature peut-elle être rouverte après expiration?

### B. Redoublement et progression

7. `FAILED` signifie-t-il automatiquement redoublement, ou faut-il une décision explicite `REPEATING`? Proposition : décision explicite, car un échec peut aussi conduire à une orientation ou à une autre décision.
8. `CONDITIONAL` autorise-t-il une promotion conditionnelle, un passage après rattrapage, ou une répétition? Qui décide et quand?
9. La progression doit-elle viser uniquement l’année scolaire immédiatement suivante? Quelles équivalences de classes/options sont autorisées?
10. Les classes ont-elles une capacité? Qui peut dépasser la limite, avec quel motif et quelle trace?

### C. Lot de promotions

11. Le lot peut-il avancer partiellement élève par élève, ou l’école exige-t-elle un tout-ou-rien? Proposition : transactions par élève, résultat visible `PARTIAL` au niveau du lot et reprise idempotente, sauf exigence métier différente.
12. Qui prépare l’aperçu, qui valide, qui exécute? Les cas sans décision ou sans classe cible sont-ils exclus ou soumis à arbitrage?

### D. Transferts et corrections

13. Un transfert externe est-il initié par l’origine, la destination ou les deux? Quelles preuves d’identité/consentement et quel accusé de réception sont requis?
14. Quelles données académiques peuvent sortir? Proposition : transmettre le strict nécessaire, ne jamais inclure les données financières par défaut; confirmer le format et le mécanisme d’acceptation du tenant destinataire.
15. Après clôture, qui peut demander, approuver et exécuter une correction? Motif obligatoire dans tous les cas? Faut-il autoriser une réouverture d’année ou uniquement produire une nouvelle version et recalculer les dépendances?
16. Après correction d’une note/délibération, le bulletin antérieur reste-t-il consultable comme version historique? Qui doit recevoir le nouveau bulletin et comment prouver la notification?

### E. Notifications

17. En attendant une configuration email/SMS réelle, l’école accepte-t-elle un statut visible uniquement dans EduNova, marqué non notifié?

## 7. Architecture corrective proposée et ordre recommandé

1. **Valider les règles ci-dessus**, particulièrement les rôles, décisions, capacité, séparation des validations et données de transfert. Sans cela, les états et permissions seraient des choix techniques arbitraires.
2. **Phase 2G-B — candidature/admission :** modèle candidat distinct de l’élève; transitions contrôlées; pièces privées, tenant-scopées, contrôlées par format/taille; audit des transitions; acceptation motivée; conversion vers inscription en transaction et idempotente; détection des doublons; état de notification honnête.
3. **Phase 2G-C — redoublement :** décision explicite; contrôle des périodes/décisions et de la classe cible; nouvelle inscription/affectation tenant-scopée; maintien intact de l’historique; transaction idempotente; capacité vérifiée si la règle est confirmée.
4. **Phase 2G-D — promotion en lot :** prévisualisation sans écriture, instantané versionné des élèves et décisions, validation humaine, exécution traçable par élève, clés d’idempotence et reprise; état du lot explicitement partiel si nécessaire. Éviter une transaction globale sans décision sur l’atomicité métier.
5. **Phase 2G-E — transfert :** conserver le transfert interne séparé; créer un processus externe distinct avec consentement/identité, paquet minimal exportable, confirmation du destinataire et clôture coordonnée; exclure les finances par défaut.
6. **Phase 2G-F — corrections :** workflow motivé/versionné, contrôle de l’autorité et de la version attendue, conservation des versions, invalidation des décisions dépendantes, nouvelle publication du bulletin et suivi des destinataires.
7. **Phase 2G-G — RBAC/tenants :** matrice exhaustive route × rôle × tenant, y compris téléchargements de pièces; décisions de moindre privilège pour caisse/comptabilité; test de tous les refus directs API.
8. **Phase 2G-H — régression et E2E :** parcours complet depuis candidature jusqu’à l’année suivante, plus refus, pièces manquantes, redoublement, lot interrompu/repris, transfert externe refusé et accès intertenant tenté.

Chaque sous-phase devrait livrer un rapport de preuves et rester séparée; la validation par l’utilisateur est requise avant de passer à la suivante selon la mission.

## 8. Tests et critères d’acceptation à préparer

### Candidature/admission

- Candidature complète acceptée; incomplète; demande et réception d’un complément; refus motivé; expiration/annulation; doublon de candidat/élève; double conversion; erreur de conversion; document invalide/trop volumineux; accès d’un autre tenant; rôle interdit.
- Vérifier qu’aucune inscription n’est créée avant une acceptation validée, et qu’une répétition de la conversion ne crée ni second élève ni seconde affectation.

### Redoublement

- Cas normal et décision explicite validée; absence ou décision incompatible; classe/option inactive, inexistante ou pleine; doublon/rejeu; tenant étranger; échec au milieu de la transaction.
- Vérifier une inscription cible cohérente, l’historique inchangé et une seule affectation active pour l’année cible.

### Promotion en lot

- Lot réussi, élèves exclus, décision manquante, classe pleine, plusieurs cibles, doublon, exécution répétée, interruption/reprise, erreur par élève et modification concurrente d’une décision.
- Vérifier l’absence d’écriture à la simulation, l’instantané validé, les résultats individuels durables et un état de lot jamais déclaré complet quand une ligne échoue.

### Transfert et corrections

- Séparer changement interne, sortie externe, réception/désaccord du destinataire et tentative d’accès intertenant; vérifier la provenance et l’absence de données financières par défaut.
- Corriger une note après clôture avec motif/version, invalider une décision devenue obsolète, re-délibérer et publier une nouvelle version de bulletin tout en gardant l’ancienne consultable.

### RBAC, multi-tenant et environnement de test

- Tester directement les endpoints et téléchargements pour les huit profils, un tenant différent, membership suspendu et identifiants d’une autre école. Vérifier le rôle caisse distinct de comptabilité et la limitation des champs élèves.
- Utiliser uniquement bases en mémoire, `tmp_path` ou instance jetable. Ne jamais cibler `edunova/audit.sqlite3` ou une base locale existante.
- Pour chaque scénario, vérifier résultat métier, lignes et états écrits, transaction/rollback, audit, idempotence et absence de fuite intertenant; un test ignoré ou simulé doit le signaler explicitement.

## 9. Références examinées

- Admission/inscription : `src/academic/application/use_cases/enroll_student.py`, `src/presentation/api/routes/enrollments.py`, `src/infrastructure/repositories/sqlite_enrollment_repository.py`, `frontend/src/features/enrollments/EnrollmentsPage.tsx`.
- Décision annuelle et promotion : `src/academic/application/use_cases/manage_annual_reviews.py`, `src/presentation/api/routes/annual_reviews.py`, `src/academic/application/use_cases/apply_student_promotion.py`, `src/presentation/api/routes/student_assignments.py`.
- Modèle scolaire et transferts : `src/academic/domain/entities/academic_class.py`, `academic_year.py`, `enrollment.py`, `src/infrastructure/repositories/sqlite_enrollment_repository.py`.
- Corrections et bulletins : `src/academic/application/use_cases/correct_academic_record.py`, `correct_report_card.py`, `src/presentation/api/routes/academic_records.py`, `report_cards.py`, `src/infrastructure/repositories/sqlite_report_card_repository.py`.
- Authentification et rôles : `src/presentation/api/dependencies/auth.py`, `src/tenancy/domain/entities/membership.py`, `src/presentation/api/routes/students.py`, `student_documents.py`.
- Preuves antérieures consultées : `docs/audits/implementation/phase-2a-audit-cycle-scolaire.md`, `phase-2e-deliberation-progression.md`, `phase-2f-validation-e2e.md`, `rapport-final-phase-2.md`.
- Tests pertinents : `tests/integration/test_sqlite_enrollment_repository.py`, `test_annual_reviews_http.py`, `test_school_years_assignments_http.py`, `test_fifty_decisions_lifecycles_http.py`, `tests/isolated/test_student_promotion_http_isolated.py`, `tests/integration/test_school_cycle_e2e_isolated.py`.

## Conclusion et point d’arrêt

**Verdict CTO initial : le noyau de promotion individuelle et d’inscription est solide sur les cas testés, mais le produit ne couvre pas encore le cycle complet de l’admission à la progression annuelle sans intervention manuelle.** Les absences majeures sont la candidature, le redoublement, le traitement en lot et la réception du transfert externe. Il faut arrêter les règles métier avant d’implémenter ces parcours.

Cette Phase 2G-A n’a modifié aucun code, aucune migration, aucune base ni aucune branche; elle n’a lancé aucun test. Le seul ajout de cette sous-phase est ce rapport non suivi. **Je m’arrête ici et attends la validation explicite de l’audit et des décisions métier avant toute implémentation.**
