# EduNova — Audit de sécurité des endpoints V1

> **Statut :** audit documentaire du code de `main` au commit `0cfcaeb20b028250d8d6626fbcee333ca72c070c`.  
> **Nature :** inspection statique des routes, dépendances, cas d’usage et dépôts SQLite. Aucun test d'intrusion ni test dynamique exhaustif n'est revendiqué.  
> **Périmètre :** API FastAPI, authentification, autorisation RBAC, isolation multi-tenant, portails élève/parent, finances, bulletins et endpoints IA.  
> **Garde-fous :** rapport uniquement ; aucune modification de logique, permission, contrat API ou schéma.

## 1. Synthèse exécutive

L'API dispose déjà de contrôles structurants : validation des access tokens, vérification du compte actif, contrôle du tenant et de l'appartenance active, rôles portés par le membership, filtrage tenant dans plusieurs dépôts sensibles, contrôle explicite des liens parent-enfant et séparation des rôles financiers.

**Point prioritaire à instruire :** deux endpoints IA destinés au personnel acceptent les rôles `PROF` / `TEACHER`, mais leur flux visible ne vérifie pas que l'enseignant est affecté à la classe ou à l'élève ciblé. Les cas d'usage vérifient le tenant et l'existence de l'objet, pas l'affectation pédagogique. Si la politique attendue est « un enseignant ne voit que ses classes/élèves », il existe un risque d'accès horizontal intra-établissement aux données scolaires.

Aucune exploitation n'a été démontrée. La priorité est **P1 — validation métier et test d'autorisation requis avant pilote réel**.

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

### SEC-API-001 — Autorisation pédagogique insuffisamment contextualisée sur les endpoints IA

**Priorité : P1 — à confirmer par décision métier et tests négatifs.**

Endpoints concernés :
- `POST /ai/report-cards/{report_card_id}/feedback`
- `POST /ai/students/{student_id}/risk-diagnosis?academic_period_id=...`

Éléments observés :
- `src/presentation/api/routes/ai_pedagogical.py` définit `_staff = [Depends(require_role("ADMIN", "DIRECTION", "PROF", "TEACHER"))]`.
- Les deux handlers transmettent le tenant et l'identifiant de l'objet au cas d'usage, mais ne transmettent pas l'identité de l'enseignant.
- `GenerateReportCardAIFeedback.execute` charge le bulletin par `(report_card_id, tenant_id)`.
- `GenerateStudentRiskAIDiagnosis.execute` vérifie l'élève par `(student_id, tenant_id)`.
- Aucun contrôle d'affectation enseignant-classe-matière n'apparaît dans ces deux cas d'usage inspectés.

**Risque conditionnel :** tout enseignant membre du tenant pourrait demander une analyse IA d'un bulletin ou d'un élève de l'établissement, même sans affectation à cet élève. Cela peut élargir l'accès aux notes, à l'assiduité et aux données nominatives.

**Décision requise :** préciser si un enseignant peut consulter :
1. uniquement les élèves de ses classes affectées ;
2. uniquement les bulletins des matières qu'il enseigne ;
3. ou tous les dossiers de l'établissement.

**Critères de correction si le périmètre est limité :**
- authentifier l'acteur dans le handler ;
- vérifier l'affectation active enseignant-classe-année, et éventuellement matière ;
- appliquer le même contrôle aux deux endpoints IA ;
- retourner 403 ou 404 sans révéler l'existence d'un objet hors périmètre ;
- tester un enseignant affecté, un enseignant non affecté, un autre tenant et une affectation inactive.

Aucun changement de permission n'est appliqué dans cette PR documentaire.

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
