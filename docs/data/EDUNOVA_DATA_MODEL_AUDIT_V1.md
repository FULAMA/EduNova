# EduNova — Audit du modèle de données V1

> **Statut :** inspection statique des migrations SQLite, du runner et des dépôts principaux sur `main` au commit `0cfcaeb20b028250d8d6626fbcee333ca72c070c`.  
> **Limite :** aucun accès ni aucune modification de `edunova.db` ou `edunova_dev.db`. Le présent document n'est pas une inspection de données de production.

## 1. Synthèse

Le modèle a évolué vers un modèle multi-tenant avec plusieurs bonnes garanties structurelles :
- identifiants composites incluant `tenant_id` sur plusieurs agrégats ;
- clés étrangères composites empêchant des associations entre établissements ;
- index de recherche tenant-scoped ;
- contraintes `CHECK` pour plusieurs statuts et montants ;
- migrations versionnées, ordonnées et exécutées dans un savepoint ;
- historique/versionnement pour des dossiers académiques, présences et bulletins ;
- immutabilité de certaines écritures financières et traces d'audit.

Le schéma comprend au moins 51 migrations numérotées dans le dépôt inspecté. Ce nombre est un inventaire de fichiers, pas une preuve que chaque base locale a appliqué toutes les migrations.

**Conclusion :** la direction multi-tenant est saine sur les tables principales. Les risques résiduels sont surtout liés à la cohérence entre contraintes SQL et règles de domaine, à la couverture des requêtes tenant-scoped, à la gestion des cycles de vie et à la précision financière. Les points ci-dessous doivent être validés par tests sur une base temporaire créée pour les tests — jamais sur les bases protégées.

## 2. Carte conceptuelle des domaines

| Domaine | Entités / tables observées | Relations principales |
|---|---|---|
| Identité | `users`, `memberships`, identités externes, refresh/revoked/consumed tokens, nonces Google, TOTP anti-replay | Un compte utilisateur peut avoir plusieurs memberships dans plusieurs établissements |
| Tenancy | `tenants` | Un établissement est le périmètre de cloisonnement |
| Référentiel académique | `academic_years`, `academic_periods`, `academic_calendars`, `academic_classes`, `subjects`, `academic_options`, `class_options`, `class_subjects` | Années, périodes, classes, matières et options sont rattachées au tenant |
| Élèves / inscriptions | `students`, `enrollments`, `student_assignments`, `student_user_links` | Élève tenant-scoped, inscription annuelle, affectation classe/option et lien vers un compte |
| Évaluation | `student_academic_records`, `subject_results`, historiques, délibérations, `report_cards`, litiges de notes | Dossiers et bulletins versionnés, liés aux périodes et aux élèves |
| Vie scolaire | `attendance_records`, `attendance_history` | Présence par élève, classe, année, période et date |
| Finance | `billing_charges`, `billing_payments`, `billing_receipts`, types de frais, affectations, contre-écritures, rappels | Frais par élève, paiements et reçus par tenant |
| Relations familiales | `parent_student_links` | Relation N:M parent ↔ élève par établissement |
| Affectations enseignants | `teacher_assignments` | Enseignant ↔ classe ↔ matière ↔ année ↔ tenant |
| Audit / cycle de vie | `school_profile_audit`, `lifecycle_audit_events` et événements de cycle de vie | Traçabilité des changements et acteurs |

Cette carte est indicative ; elle ne remplace pas un diagramme ERD exhaustif généré à partir du schéma réel.

## 3. Garanties d'intégrité positives observées

### 3.1 Cloisonnement multi-tenant

- Les migrations `002` à `010` ajoutent le tenant aux référentiels et aux dossiers académiques.
- `migration_008_cross_tenant_integrity.py` ajoute des clés composites `(tenant_id, id)` et des clés étrangères composites pour les associations classe/matière/options.
- `migration_016_tenant_scoped_academic_record_key.py` définit la clé académique en incluant le tenant et rattache l'élève par clé composite.
- `migration_047_enrollments_tenant_integrity.py` reconstruit `enrollments` avec des références composites vers l'élève, l'année et la classe du même tenant.
- Les dépôts inspectés `sqlite_student_repository.py`, `sqlite_report_card_repository.py` et `sqlite_enrollment_repository.py` incluent le tenant dans leurs filtres.

**À conserver comme invariant :** toute lecture, mutation, jointure, export ou suppression d'une donnée appartenant à un établissement doit inclure le tenant dans le périmètre SQL ou dans une vérification équivalente, y compris les sous-requêtes.

### 3.2 Contraintes métier au niveau SQL

- Présences : statuts limités à PRESENT/ABSENT/LATE, booléen de justification, version positive, unicité élève/date/tenant et cohérence PRESENT non justifié (`migration_022_attendance.py`).
- Finance : montant positif, devise USD/CDF, statuts contrôlés, unicité tenant/idempotency key et tenant/receipt number (`migration_024_billing.py`).
- Bulletins : états DRAFT/ISSUED/SUPERSEDED, versions positives et unicité tenant/élève/période/version (`migration_031_report_cards.py`).
- Matricule : unicité par établissement (`migration_043_student_registration_number.py`).
- Calendriers : nom non vide et unicité insensible à la casse par tenant (`migration_048_academic_calendars.py`).
- Historique du profil établissement : contraintes d'action et triggers interdisant UPDATE/DELETE (`migration_050_school_profile_audit.py`).

### 3.3 Finance et immutabilité

Les migrations `035` à `038` renforcent l'intégrité des contre-écritures, des reçus et des paiements. La migration `051` introduit des statuts de cycle de vie et réinstalle un trigger empêchant la modification directe des paiements ; les corrections doivent passer par une contre-écriture.

C'est une bonne base pour une piste d'audit comptable. Elle doit être couverte par des tests qui vérifient le montant net, l'idempotence, la devise, les références de reçus et l'impossibilité de modifier/supprimer une écriture confirmée.

## 4. Risques et décisions à instruire

### DATA-001 — Cohérence tenant/membership au-delà des clés étrangères

**Priorité : P2 — intégrité de domaine.**

Les tables `parent_student_links` et `teacher_assignments` référencent `users(id)` pour les personnes, et l'établissement via `tenant_id`. La base ne porte pas de clé étrangère composite vers le membership correspondant (utilisateur + tenant + rôle actif).

Les cas d'usage de création inspectés compensent cela :
- `LinkParentStudent` vérifie le membership PARENT actif et l'élève actif dans le tenant.
- `AssignTeacher` vérifie le membership enseignant actif, la classe, la matière et l'année dans le tenant.

**Risque résiduel :** une écriture hors de ces cas d'usage (script, migration, import, futur endpoint) pourrait créer une relation vers un utilisateur sans membership correspondant. Une désactivation ultérieure du membership ne supprime pas automatiquement les affectations/liens historiques.

**Action :** conserver les contrôles de domaine comme passage obligatoire, auditer les chemins d'import/admin, et décider si les relations doivent être suspendues/archivées automatiquement lors de la révocation d'un membership. Ne pas ajouter de cascade destructive.

### DATA-002 — Règle de cardinalité des inscriptions annuelles

**Priorité : P2 — validation métier.**

La migration `047` garantit l'unicité `(tenant_id, student_id, academic_year_id)`. Cela signifie qu'un élève ne peut avoir qu'une seule ligne d'inscription par année et établissement.

**À ratifier :** le transfert entre classes/sections au cours d'une même année doit-il modifier l'inscription existante, créer un historique de transfert distinct, ou autoriser plusieurs inscriptions successives ? Le modèle doit préserver les mouvements sans contourner l'unicité.

### DATA-003 — Précision et règles de devise en finance

**Priorité : P1 — contrôle financier avant pilote.**

Les migrations stockent les montants en texte et appliquent certaines validations avec `CAST(... AS DECIMAL)`. L'API indique explicitement que USD et CDF sont conservés séparément sans conversion.

**Tests obligatoires :**
- parser et calculer en Decimal côté domaine, jamais en float binaire ;
- vérifier les arrondis et l'échelle attendue pour USD et CDF ;
- refuser toute somme entre devises différentes sans opération de conversion explicite ;
- vérifier les paiements partiels, soldes négatifs, excédents, annulations et contre-écritures ;
- contrôler que les contraintes SQL rejettent les chaînes non numériques et les valeurs hors domaine.

La validation par `CAST` SQLite doit être testée avec des valeurs malformées ; ne pas supposer qu'elle garantit seule une représentation décimale exacte.

### DATA-004 — Liens parent/élève et enseignants : historique de statut

**Priorité : P2 — gouvernance des relations.**

Les tables de liens parent et d'affectations enseignants portent une relation et une date de création, mais les migrations inspectées ne montrent pas de statut métier actif/inactif ni de date de fin sur ces relations.

**Décision :** définir le comportement lorsqu'un responsable légal change, qu'un élève quitte l'école, qu'un enseignant change de classe ou qu'un membership est suspendu. Préserver l'historique et empêcher l'accès actif sans supprimer les preuves passées.

### DATA-005 — Historique de cycle de vie et identité de l'acteur

**Priorité : P2 — auditabilité.**

`school_profile_audit` est immuable par trigger, mais `actor_user_id` est stocké sans clé étrangère vers `users`. C'est peut-être intentionnel pour conserver la trace après suppression ou anonymisation du compte ; cette décision n'est pas explicitée par la migration.

**Décision :** définir la politique de rétention, d'anonymisation, de suppression et de conservation de l'identité d'acteur. Vérifier aussi que `lifecycle_audit_events` ne permet pas d'altérer les événements déjà enregistrés.

### DATA-006 — Stratégie de suppression et rétention des données de mineurs

**Priorité : P1 — décision produit/juridique avant données réelles.**

Le schéma couvre des dossiers scolaires, coordonnées, notes, présences, relations familiales et traces financières. Les règles de conservation, export, rectification, clôture d'établissement et anonymisation doivent être définies par catégorie de données et par rôle.

Aucune conformité juridique n'est conclue dans cet audit. Une validation locale compétente est nécessaire avant exploitation de données réelles de mineurs.

## 5. Migrations et exploitation

### Contrôles positifs

- `MigrationRunner` découvre les modules numérotés, vérifie `schema_migrations`, applique les versions triées et enregistre la date d'application.
- L'ensemble est encapsulé dans un savepoint ; une exception déclenche un rollback au savepoint.
- `SQLiteDatabase` active `PRAGMA foreign_keys = ON` sur chaque connexion fichier et sur la connexion mémoire.
- `SQLiteDatabase._reject_ambiguous_existing_database` refuse d'initialiser une base avec tables applicatives mais sans historique de migrations, afin de ne pas écraser une base ambiguë.

### Garde-fous d'exploitation requis

1. Backup vérifié avant toute migration en environnement réel.
2. Test de restauration sur un environnement séparé.
3. Vérification de `PRAGMA foreign_key_check` après migration.
4. Vérification de `schema_migrations` et des versions attendues.
5. Tests de migration sur base vide et copie anonymisée de chaque ancienne version supportée.
6. Ne jamais exécuter les migrations de validation sur les bases personnelles `edunova.db` ou `edunova_dev.db`.

## 6. Matrice de tests de données

| Test | Résultat attendu |
|---|---|
| Associer une classe du tenant A à une matière du tenant B | Rejet par FK composite |
| Inscrire un élève du tenant A dans une classe du tenant B | Rejet |
| Lire un élève par ID avec tenant B alors qu'il appartient à A | Aucun résultat |
| Réutiliser un matricule dans le même tenant | Rejet |
| Réutiliser un matricule dans deux tenants distincts | Autorisé si les identifiants de ligne sont distincts |
| Créer deux inscriptions du même élève pour la même année/tenant | Rejet selon la règle actuelle |
| Enregistrer deux présences pour le même élève/date/tenant | Rejet |
| Marquer PRESENT avec justification | Rejet |
| Créer un paiement avec devise autre que USD/CDF | Rejet |
| Réutiliser une clé d'idempotence de paiement dans le même tenant | Rejet |
| Réutiliser un numéro de reçu dans le même tenant | Rejet |
| Modifier un paiement confirmé directement | Rejet par trigger |
| Modifier/supprimer une ligne school_profile_audit | Rejet par trigger |
| Créer un lien parent sans membership PARENT actif | Rejet par cas d'usage |
| Créer une affectation sans membership enseignant actif | Rejet par cas d'usage |
| Révoquer un membership avec des relations historiques | Historique conservé, accès actif refusé |

## 7. Ordre de travail recommandé

1. **P1 :** tests de précision monétaire et de contre-écriture.
2. **P1 :** politique de rétention et protection des données de mineurs.
3. **P2 :** tests inter-tenant exhaustifs sur chaque repository/use case.
4. **P2 :** décider le cycle de vie des relations parent/enseignant.
5. **P2 :** formaliser les transferts et réinscriptions dans une même année.
6. **P2 :** vérifier l'immutabilité de tous les journaux et l'identité d'acteur.
7. **P3 :** générer un ERD depuis un schéma de test et l'ajouter à la documentation.

## 8. Références inspectées

- `src/infrastructure/persistence/database.py`
- `src/infrastructure/persistence/migrations/runner.py`
- migrations `002`, `008` à `012`, `016`, `020), `022), `024), `031), `035` à `038), `042) à `051`
- `src/infrastructure/repositories/sqlite_student_repository.py`
- `src/infrastructure/repositories/sqlite_enrollment_repository.py`
- `src/infrastructure/repositories/sqlite_report_card_repository.py`
- `src/infrastructure/repositories/sqlite_parent_student_link_repository.py`
- `src/identity/application/use_cases/link_parent_student.py`
- `src/academic/application/use_cases/assign_teacher.py`
