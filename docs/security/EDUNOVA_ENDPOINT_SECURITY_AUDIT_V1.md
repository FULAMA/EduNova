# EduNova — Audit de sécurité des endpoints V1

> **Statut :** audit documentaire du code de `main` au commit `0cfcaeb20b028250d8d6626fbcee333ca72c070c`.  
> **Nature :** inspection statique des routes, dépendances, cas d’usage et dépôts SQLite. Aucun test d'intrusion ni test dynamique exhaustif n'est revendiqué.  
> **Périmètre :** API FastAPI, authentification, autorisation RBAC, isolation multi-tenant, portails élève/parent, finances, bulletins et endpoints IA.  
> **Garde-fous :** rapport uniquement ; aucune modification de logique, permission, contrat API ou schéma.

## 1. Synthèse exécutive

L'API dispose déjà de contrôles structurants : validation des access tokens, vérification du compte actif, contrôle du tenant et de l'appartenance active, rôles portés par le membership, filtrage tenant dans plusieurs dépôts sensibles, contrôle explicite des liens parent-enfant et séparation des rôles financiers.

**Point prioritaire confirmé par inspection du code et des tests existants :** deux endpoints IA acceptent les rôles `PROF` / `TEACHER` sans vérifier l'affectation pédagogique de l'acteur. Le test `test_ai_report_card_feedback_generation` obtient HTTP 200 avec un enseignant qui ne possède aucune affectation enseignant-classe-matière dans le contexte de test. Le helper crée une affectation de l'élève, mais aucune affectation de l'enseignant.

La priorité est **P0 — à corriger ou à restreindre avant tout pilote utilisant des données réelles**. Il s'agit d'un défaut d'autorisation observable dans le code et encodé dans le comportement attendu par le test actuel ; aucune exploitation externe n'est revendiquée.

## 2. Contrôles positifs observés

| Contrôle | Observation dans le code | Évaluation |
|---|---|---|
| Access token | `src/presentation/api/dependencies/auth.py` : type `access`, `sub` UUID, utilisateur existant et actif | Présent |
| Contexte tenant | Même fichier : `tenant_id` issu du JWT, établissement actif et membership actif | Présent |
| RBAC | `require_role` consulte le rôle du membership actif dans le tenant, pas uniquement le rôle global du compte | Présent |
| Alias enseignant | `MembershipRole.parse` convertit `TEACHER` vers `PROF` | Présent au niveau domaine |
| Finance | `FINANCE_ROLES` = ADMIN, DIRECTION, ACCOUNTANT, CASHIER ; gestion des types de frais réservée à ADMIN/DIRECTION | Séparation présente |
| Portail parent | Les consultations de bulletins vérifient `is_parent_of(tenant_id, parent_user_id, student_id)` | Contrôle explicite |
| Portail élève | Le profil est résolu à partir de l'utilisateur authentifié et du tenant | Contrôle par lien de compte |
| Données tenant | Les dépôts étudiants et bulletins consultés filtrent par `tenant_id` | Présent sur les méthodes inspectées |
| Authentification | Inscription établissement, inscription utilisateur et login utilisent un rate limiter | Présent sur ces flux |
| 2FA | Les endpoints setup/verify comparent l'identifiant demandé à l'utilisateur authentifié | Contrôle explicite |

Exemples de preuves :
- `src/presentation/api/dependencies/auth.py` : `get_current_user`, `get_tenant_context`, `require_role`.
- `src/tenancy/domain/entities/membership.py` : enum et normalisation du rôle.
- `src/infrastructure/repositories/sqlite_student_repository.py` : `WHERE id = ? AND tenant_id = ?`.
- `src/infrastructure/repositories/sqlite_report_card_repository.py` : recherche par tenant, étudiant et statut publié.
- `src/infrastructure/repositories/sqlite_parent_student_link_repository.py` : vérification du lien parent-enfant.
- `src/presentation/api/routes/parent_portal.py` et `src/academic/application/use_cases/generate_parent_portal_ai_summary.py`.

## 3. Constat prioritaire

### SEC-API-001 — Absence de contrôle d'affectation enseignant sur les endpoints IA

**Priorité : P0 — blocage avant pilote avec données réelles.**

Endpoints concernés :
- `POST /ai/report-cards/{report_card_id}/feedback`
- `POST /ai/students/{student_id}/risk-diagnosis?academic_period_id=...`

Éléments observés :
- `src/presentation/api/routes/ai_pedagogical.py` définit `_staff = [Depends(require_role("ADMIN", "DIRECTION", "PROF", "TEACHER"))]`.
- Les deux handlers transmettent le tenant et l'identifiant de l'objet au cas d'usage, mais ne transmettent pas l'identité de l'enseignant.
- `GenerateReportCardAIFeedback.execute` charge le bulletin par `(report_card_id, tenant_id)`, puis ses données de snapshot ; aucun acteur n'est reçu.
- `GenerateStudentRiskAIDiagnosis.execute` vérifie l'élève par `(student_id, tenant_id)`, puis charge notes et présences ; aucun acteur n'est reçu.
- `tests/integration/test_ai_pedagogical_http.py::test_ai_report_card_feedback_generation` crée un compte TEACHER et appelle le endpoint avec succès. Le helper `_seed_academic_context` crée un `StudentAssignment` actif pour l'élève, mais ne crée aucun `TeacherAssignment` pour l'enseignant du test. Le test attend HTTP 200.
- Le test `test_ai_student_risk_diagnosis` couvre DIRECTION, pas un enseignant affecté/non affecté.
- À l'inverse, `GET /teacher/assignments` passe l'identifiant de l'utilisateur authentifié au cas d'usage, et `AssignTeacher` valide le membership enseignant actif ainsi que classe, matière et année du tenant.

**Impact :** un enseignant membre du tenant peut obtenir le feedback IA d'un bulletin d'un élève auquel il n'est pas affecté. Le même défaut de contrôle d'acteur est présent dans le flux de diagnostic de risque, dont l'accès TEACHER/PROF est autorisé par le décorateur. Les réponses contiennent des informations nominatives, des résultats scolaires et/ou des données d'assiduité.

**Décision produit recommandée, à ratifier :**
1. Par défaut, limiter les deux fonctions IA à ADMIN/DIRECTION tant que le périmètre enseignant n'est pas défini.
2. Si l'accès enseignant est nécessaire, exiger une affectation active dans le tenant et l'année de l'élève.
3. Pour le feedback d'un bulletin complet, décider explicitement si une affectation à une seule matière suffit ou si cette fonction doit rester réservée à la Direction ; ne pas exposer toutes les notes à partir d'une affectation partielle.
4. Pour le diagnostic de risque, décider si l'enseignant titulaire, le professeur principal ou tout enseignant affecté peut consulter les indicateurs agrégés.

**Critères de correction et de test :**
- passer l'identité authentifiée au cas d'usage ou à un service de politique d'accès centralisé ;
- vérifier la relation enseignant → classe/élève → année active, et la matière si nécessaire ;
- refuser par défaut les acteurs dont le périmètre n'est pas explicitement défini ;
- appliquer le contrôle aux deux endpoints et à tout nouvel endpoint IA analogue ;
- ajouter des tests pour enseignant affecté, enseignant non affecté, affectation expirée/inactive, classe différente, autre tenant et rôles ADMIN/DIRECTION ;
- mettre à jour le test existant : le succès nominal doit créer explicitement une TeacherAssignment valide ; ajouter un test qui prouve que l'enseignant non affecté reçoit 403/404 ;
- vérifier qu'aucune réponse d'erreur ne révèle l'existence d'un élève ou bulletin hors périmètre.

Aucun changement de permission ou de logique applicative n'est appliqué dans cette PR documentaire.

## 4. Points de vigilance complémentaires

### SEC-API-002 — Endpoint de compatibilité d'analyse de risque

**Priorité : P3 — dette de compatibilité.**

`POST /academic-risk` est marqué `deprecated=True` et accepte des indicateurs transmis par le client (moyenne, assiduité, absences), au lieu de charger un dossier d'élève par tenant. Il reste protégé par `require_role("ADMIN")`, mais ne constitue pas une source métier autoritative.

Action recommandée : maintenir la dépréciation, documenter le remplacement par `GET /academic-risk/students/{student_id}/periods/{academic_period_id}`, puis retirer l'ancien endpoint selon une politique de versionnement annoncée. Ne pas supprimer sans vérifier les consommateurs frontend/API.

### SEC-API-003 — Portée des données élève accessibles aux rôles financiers

**Priorité : P2 — revue de minimisation.**

Les routes `GET /students` et `GET /students/{student_id}` autorisent les rôles finance via `require_finance_role()`. Cela peut être justifié par la facturation, mais la réponse doit être limitée aux données nécessaires au recouvrement.

Action recommandée : examiner les champs exacts de `StudentSummaryResponse` et vérifier qu'aucune donnée non nécessaire (coordonnées privées, informations sensibles ou données pédagogiques) n'est exposée aux rôles ACCOUNTANT/CASHIER. Définir des tests de contrat par rôle.

### SEC-API-004 — Endpoints de gestion des litiges de notes

**Priorité : P2 — tests d'autorisation à renforcer.**

`src/presentation/api/routes/grade_disputes.py` contient des contrôles parent/élève basés sur les liens de compte et le tenant. La logique est plus riche que le simple RBAC et mérite des tests négatifs systématiques : parent d'un autre élève, élève d'un autre tenant, lien suspendu/inactif, filtre `student_id` falsifié, et consultation d'un litige non associé.

### SEC-API-005 — CORS et configuration de production

**Priorité : P2 — vérification de configuration.**

`src/presentation/api/app.py` active `allow_credentials=True` et lit les origines autorisées depuis la configuration. Le regex localhost est limité aux environnements development/test. Les en-têtes de sécurité sont ajoutés au middleware et HSTS est activé en production.

Actions :
- vérifier que la liste de production ne contient aucun wildcard ni origine de développement ;
- vérifier le comportement derrière le reverse proxy TLS ;
- ajouter une politique CSP adaptée aux réponses HTML si l'API sert des pages HTML ;
- vérifier les en-têtes sur les réponses PDF et les erreurs, pas uniquement sur les réponses nominales.

### SEC-API-006 — Dépendances de sécurité au niveau de la route

**Priorité : P2 — assurance de couverture.**

Les routes sont réparties entre dépendances de décorateur et paramètres de handler. Cette structure est valide, mais les régressions sont faciles lors de l'ajout d'une route.

Action recommandée : automatiser un inventaire des routes FastAPI et vérifier que chaque route non publique possède un contrôle d'authentification, de tenant et de rôle approprié. Maintenir une allowlist documentée des routes publiques (`/health`, inscription, login, nonce Google, login Google, refresh et opérations de révocation fondées sur refresh token).

## 5. Matrice de couverture à tester

| Domaine | Contrôle positif | Tests négatifs indispensables |
|---|---|---|
| Auth / session | access token valide, compte actif | token refresh utilisé comme access, token expiré/révoqué, compte désactivé |
| Multi-tenant | membership actif dans le tenant du JWT | tenant inconnu, membership suspendu/révoqué, ID d'objet d'un autre tenant |
| RBAC | rôle autorisé | rôle adjacent non autorisé, rôle global différent du membership |
| Élève | ADMIN/DIRECTION créent ou modifient selon la politique | ACCOUNTANT/CASHIER tentent une mutation |
| Finance | ACCOUNTANT/CASHIER enregistrent un paiement | PROF/PARENT/STUDENT tentent une lecture ou mutation finance |
| Parent | parent consulte un enfant lié | enfant non lié, lien d'un autre tenant, lien inactif |
| Élève | élève consulte son propre dossier | substitution d'un autre student_id ou report_card_id |
| Enseignant | enseignant consulte ses affectations | enseignant non affecté cible un élève/bulletin (SEC-API-001) |
| Bulletins | lecture uniquement des bulletins publiés appartenant au profil | brouillon, bulletin d'un autre élève, bulletin d'un autre tenant |
| PDF / reçus | téléchargement avec même périmètre que la lecture | ID/numéro deviné, objet d'un autre tenant |
| IA | données source accessibles et contextualisées | appel sur objet hors affectation, prompt injection via données scolaires, réponse contenant des données d'un autre élève |
| Litiges | parent/élève dépose pour son propre périmètre | faux student_id, litige d'un tiers, rôle non habilité à résoudre |

## 6. Plan d'action recommandé

| Rang | Action | Critère de sortie |
|---|---|---|
| P1 | Ratifier le périmètre d'accès enseignant et traiter SEC-API-001 | décision métier écrite + tests 403/404 |
| P1 | Ajouter une suite systématique d'isolation tenant sur les routes sensibles | tests croisés tenant A / tenant B |
| P2 | Vérifier la minimisation des champs des réponses étudiants par rôle | contrat API par rôle validé |
| P2 | Renforcer les tests parent/enfant, élève/profil et litiges | tests de substitution d'identifiants |
| P2 | Vérifier CORS, TLS, CSP et en-têtes en environnement de déploiement | preuve de configuration et tests HTTP |
| P2 | Inventorier automatiquement les routes publiques et protégées | test CI de couverture des dépendances |
| P3 | Retirer l'endpoint de compatibilité après migration des consommateurs | aucun consommateur restant |

## 7. Limites et statut de validation

- Audit réalisé par lecture du code sur `main`, pas par pentest.
- Les dépôts inspectés montrent des filtres tenant sur plusieurs entités, mais toutes les requêtes SQL du projet n'ont pas été auditées exhaustivement dans ce document.
- La couverture CI verte ne prouve pas à elle seule l'absence de BOLA/IDOR ou de fuite inter-tenant.
- Les décisions de portée fonctionnelle (notamment pour les enseignants) restent à ratifier.
- Aucun accès à des données réelles d'élèves, aucun déploiement et aucune modification de base n'ont été effectués.

## 8. Références de code inspectées

- `src/presentation/api/dependencies/auth.py`
- `src/presentation/api/app.py`
- `src/presentation/api/routes/ai_pedagogical.py`
- `src/academic/application/use_cases/generate_report_card_ai_feedback.py`
- `src/academic/application/use_cases/generate_student_risk_ai_diagnosis.py`
- `src/academic/application/use_cases/generate_parent_portal_ai_summary.py`
- `src/presentation/api/routes/parent_portal.py`
- `src/presentation/api/routes/student_portal.py`
- `src/presentation/api/routes/grade_disputes.py`
- `src/presentation/api/routes/billing.py`
- `src/presentation/api/routes/students.py`
- `src/infrastructure/repositories/sqlite_student_repository.py`
- `src/infrastructure/repositories/sqlite_report_card_repository.py`
- `src/infrastructure/repositories/sqlite_parent_student_link_repository.py`
- `src/tenancy/domain/entities/membership.py`


### SEC-API-007 — Accès enseignant non limité aux affectations dans les contestations de notes

**Priorité : P0 — à corriger ou à restreindre avant pilote avec données réelles.**

Endpoints concernés :
- `POST /academic/disputes`
- `GET /academic/disputes`

Éléments observés dans `src/presentation/api/routes/grade_disputes.py` :
- La soumission accepte les rôles `ADMIN`, `DIRECTION`, `TEACHER` et `PROF`.
- La liste accepte les mêmes rôles.
- Les contrôles de relation à la ressource sont présents pour `STUDENT` (lien vers son propre dossier) et `PARENT` (lien parent-enfant).
- Pour `TEACHER` / `PROF`, le handler ne consulte ni `TeacherAssignmentRepository`, ni une politique d'affectation active, ni l'identité de l'enseignant dans le cas d'usage.
- Les cas d'usage reçoivent le tenant et l'élève/période/matière, mais ne reçoivent pas l'acteur enseignant.

**Impact :** un enseignant peut potentiellement soumettre une contestation pour un élève ou consulter les contestations de tout élève du même tenant, sans relation d'affectation démontrée. Les contestations contiennent l'identité de l'élève, le motif et le contexte de notes.

**Tests existants :** `tests/integration/test_academic_grade_disputes_http.py` couvre le cloisonnement tenant, les restrictions élève/parent et le refus des rôles non autorisés, mais ne contient pas de test enseignant affecté vs non affecté. L'absence de test ne prouve pas à elle seule une exploitation ; le contrôle manquant est visible dans le handler.

**Critères de correction :**
- exiger une affectation enseignant active sur l'élève/classe/année, et matière si le litige est matière-spécifique ;
- appliquer le contrôle tant à la soumission qu'à la liste ;
- pour la liste sans `student_id`, limiter le résultat aux élèves réellement affectés, au lieu de retourner toutes les contestations du tenant ;
- décider si les enseignants peuvent déposer des contestations ou seulement les consulter ;
- tester un enseignant affecté, non affecté, affectation expirée, autre classe, autre tenant et filtre `student_id` falsifié ;
- conserver les contrôles déjà présents pour les rôles PARENT et STUDENT.

Aucun changement applicatif n'est appliqué dans cette PR documentaire.


## 6. Inventaire ciblé des routes exposées aux enseignants

Inspection des route handlers de l'API identifiant les routes qui acceptent explicitement `PROF` / `TEACHER` :

| Endpoint | Accès enseignant observé | Relation à l'affectation | Conclusion |
|---|---|---|---|
| `POST /ai/report-cards/{report_card_id}/feedback` | Oui via `_staff` | Aucune dans handler/use case ; test actuel valide un enseignant non affecté | SEC-API-001 P0 |
| `POST /ai/students/{student_id}/risk-diagnosis` | Oui via `_staff` | Aucune vérification de l'acteur dans le handler/use case | SEC-API-001 P0 |
| `POST /academic/disputes` | Oui via contrôle de rôle explicite | Aucun contrôle TeacherAssignment | SEC-API-007 P0 |
| `GET /academic/disputes` | Oui via contrôle de rôle explicite | Pas de filtrage par affectation ; liste potentiellement à l'échelle du tenant | SEC-API-007 P0 |
| `GET /teacher/assignments` | Oui | Utilise l'identité authentifiée comme filtre enseignant | Contrôle acteur propre observé |
| `GET /teacher-assignments` | Non, ADMIN/DIRECTION | Consultation de gestion | Non concerné par accès enseignant |

Contrôles comparatifs inspectés :
- `/attendance/*` est actuellement réservé à ADMIN ; aucun accès enseignant n'est exposé par ces handlers.
- `/academic-records/*` est réservé à ADMIN ou ADMIN/DIRECTION selon l'opération ; aucun accès enseignant n'est exposé par les handlers inspectés.
- `/report-cards/*` expose les opérations de préparation/publication/correction à ADMIN/DIRECTION et la lecture aux comptes STUDENT via le profil de l'élève lié.
- Les portails parent et élève résolvent les ressources à partir de l'utilisateur authentifié et du tenant, avec contrôles de relation dédiés.

Cet inventaire est limité aux route handlers présents dans `src/presentation/api/routes` inspectés pour cette revue. Il ne remplace pas une génération automatique de l'inventaire OpenAPI ni une analyse dynamique de toutes les routes.
