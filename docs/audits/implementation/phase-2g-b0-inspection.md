# EduNova — Phase 2G-B0 : inspection avant implémentation

**Contrat métier :** CM-2G v1.0  
**Workspace :** `E:\EduNova-adr-implementation`  
**Branche :** `codex/adr-002-003-004-implementation`  
**HEAD inspecté :** `23baf6ec8cd4a2b5b513c68a9503ace74ce03665` (`23baf6e`)  
**Mode :** inspection ciblée; aucune base ouverte en lecture de données, aucune migration et aucun test exécutés pendant B0.

## 1. État protégé du workspace

- La branche cible et le HEAD correspondent aux références de la mission; aucune divergence avec `origin` n’est affichée.
- Le workspace contient **44 fichiers suivis modifiés** et **18 fichiers non suivis** avant ce rapport. Aucun élément n’est indexé pour commit.
- Les modifications préexistantes touchent plusieurs couches, y compris les fichiers académiques et API qui seront proches de l’admission. Le rapport Phase 2G-A et les changements du portail élève font partie des non-suivis préexistants. Aucun fichier n’a été remplacé ou supprimé.
- Aucun fichier de migration n’est modifié ou non suivi. La dernière version existante est `091`.
- Seuls `.env.example` et `frontend/.env.example` sont présents parmi les fichiers de configuration d’environnement repérés. Aucun secret n’a été lu. Les bases locales (`edunova/audit.sqlite3`, `.pytest-work`, `.mypy_cache`) n’ont pas été ouvertes ou modifiées.
- 17 processus `postgres` et 3 processus `python` sont visibles; leurs arguments et fichiers ouverts ne peuvent pas être identifiés ici. Aucun n’a été arrêté. Aucun test ou serveur n’a été lancé.

## 2. Architecture observée et composants réutilisables

### 2.1 Domaines et couches

Le projet sépare les entités de domaine (`src/<domain>/domain`), use cases/interfaces (`application`), repositories (`infrastructure/repositories`) et routes/schémas (`presentation/api`). Les routes utilisent `TenantContext`, `get_current_user`, `require_role` ou `require_permission`; les services sont assemblés par `container.py`/`dependencies.py`. Cette organisation convient à un domaine `admissions` distinct du domaine des élèves, sans créer un système scolaire parallèle.

Aucune entité, route ou page de candidature n’a été trouvée. L’inscription actuelle est directe : `POST /enrollments` appelle `EnrollStudent`, lequel exige un dossier élève déjà créé, une année active, une classe active et une option cohérente si elle est requise. `SQLiteEnrollmentRepository.enroll_with_assignment_atomically` garantit l’écriture conjointe de l’inscription et de l’affectation.

### 2.2 Identité élève et rapprochement

`Student`, `StudentPersonalDetails`, `CreateStudent` et `SQLiteStudentRepository` sont les composants à réutiliser à la conversion. Le dossier élève comprend des champs personnels déjà définis dans `StudentPersonalDetails`; le service de création prévient les doublons par numéro d’inscription et renvoie des rapprochements potentiels fondés sur le nom.

La règle existante ne fusionne pas automatiquement les élèves, ce qui est conforme à CM-2G. À la conversion, un matricule peut être attribué par une autorité habilitée; un candidat sans matricule ne peut pas être rapproché de façon certaine par le seul nom. Une correspondance ambiguë doit rester en attente d’une intervention autorisée.

### 2.3 Documents et chiffrement

`student_documents.py`, `StudentDocumentUploadRequest` et `SQLiteStudentDocumentRepository` démontrent un stockage BLOB chiffré par AES-GCM, une clé `EDUNOVA_DOCUMENT_ENCRYPTION_KEY`, un nonce, une empreinte SHA-256, un contrôle de signature des formats PDF/JPEG/PNG, un nom de fichier assaini, des téléchargements privés `no-store` et un audit append-only des dépôts/téléchargements/archivages.

La table `student_documents` a une clé étrangère obligatoire vers un élève. Elle ne peut donc pas porter proprement les pièces d’une candidature avant conversion. Le chemin sans risque est une table de pièces distincte, liée par `(tenant_id, application_id)` à une candidature, qui réutilise la même clé et les mêmes principes de chiffrement/intégrité, sans déplacer ni reclassifier les documents élèves. Les documents ne seront pas rendus accessibles automatiquement via le dossier élève après conversion; cette règle de conservation doit être explicite.

### 2.4 Tenant et autorisations

`get_tenant_context` extrait le tenant du jeton d’accès, puis vérifie le tenant actif et l’adhésion active. `require_role` vérifie le rôle du membership dans ce tenant. `SQLitePermissionRepository` ajoute des permissions de rôle, dérogations et délégations; les permission keys valides viennent de `ROLE_DEFAULTS`.

`MembershipRole` n’accepte actuellement que ADMIN, DIRECTION, PROF, STUDENT, PARENT, ACCOUNTANT et CASHIER. L’affectation d’un rôle par le domaine ne permet que ACCOUNTANT/CASHIER. Le répertoire du personnel et certains schémas/listes HR utilisent aussi des listes fermées sans SECRETARIAT. La base `memberships.role` n’a pas de `CHECK` de rôle dans la migration 013; l’ajout au domaine n’exige donc pas de réécriture de cette table, mais les listes applicatives et interfaces concernées doivent être adaptées. Les règles d’emploi/contrat HR ont leurs propres listes, à garder distinctes si elles ne sont pas nécessaires à l’admission.

Les permissions d’admission à ajouter doivent être déclarées dans `ROLE_DEFAULTS` et vérifiées au niveau API. SECRETARIAT peut recevoir création, lecture, mise à jour, dépôt/vérification de pièces, demande de complément, soumission et préparation; acceptation, refus et conversion restent réservés à ADMIN/DIRECTION selon CM-2G. Une permission de rôle n’est pas remplacée par un simple masquage d’écran.

## 3. Composants à adapter

| Composant | État et réutilisation | Adaptation contrôlée |
|---|---|---|
| `src/tenancy/domain/entities/membership.py` | Enum canonique et transitions auditées existent. | Ajouter SECRETARIAT; élargir uniquement la règle d’affectation de rôle appropriée et tester les anciens rôles. |
| `src/infrastructure/repositories/sqlite_permission_repository.py` | Liste centralisée des permission keys et valeurs par rôle. | Ajouter les permissions CM-2G, avec les décisions accept/refuse/convert absentes des permissions du secrétariat. |
| `src/tenancy/infrastructure/repositories/sqlite_membership_repository.py` | Lecture tenant-scopée; répertoire staff à rôles fermés. | Inclure SECRETARIAT là où il s’agit bien d’un membre du personnel, sans ajouter ce rôle aux chemins financiers ou enseignants. |
| `src/academic/application/use_cases/create_student.py`, `SQLiteStudentRepository` | Création atomique propre au dossier élève et avertissement de doublons. | Réutiliser construction/validation du modèle élève lors de la conversion, avec persistance sur une connexion transactionnelle partagée. |
| `EnrollStudent`, `SQLiteEnrollmentRepository` | Valident année/classe/option et créent inscription + affectation dans une seule transaction. | Exposer une primitive transactionnelle réutilisable pour inclure la création de l’élève et la mise à jour de la candidature, ou créer une opération d’orchestration de repository dédiée. Ne pas appeler trois repositories sur trois connexions successives. |
| `student_documents.py` et repository | Stockage privé/chiffré et audit solides, mais élève obligatoire. | Créer des endpoints/repository candidat distincts basés sur les mêmes primitives de sécurité, avec politique de taille/type par établissement bornée par un maximum système sûr. |
| `SQLitePermissionRepository`, `require_permission` | Vérification serveur via membership actif et tenant du jeton. | Ajouter et tester les clés d’admission, les dérogations et les refus sur endpoints directs. |
| `student_documents` / audit documentaire | Schéma append-only et tenant-scopé. | Ajouter une migration additive versionnée pour candidatures, politiques, pièces, audit, index et liens de conversion. Aucun ALTER destructif des tables existantes. |
| Routes étudiants/inscriptions | Contrats déjà utilisés par l’interface et par tests; les fichiers sont pré-modifiés dans le workspace. | Ajouter une route de conversion dédiée qui orchestre et journalise; garder le flux d’inscription directe fonctionnel et ne pas l’utiliser pour contourner l’acceptation. |
| Frontend | `EnrollmentsPage`, services API, routeur et droits frontend existants; plusieurs fichiers sont pré-modifiés. | Ajouter un écran/parcours de candidature intégré au routeur et des gardes ergonomiques. Le frontend reflète les droits mais ne constitue pas leur contrôle. |

## 4. Persistance et migration

Les migrations SQLite sont découvertes automatiquement par module et exécutées dans l’ordre de leur `version`. Une nouvelle migration `092` peut ajouter, sans migration de données existantes :

- politique d’admission tenant-scopée et versionnée (champs configurés, catégories de pièces, formats autorisés, limites, délais et classes/niveaux visés) ;
- candidatures avec identifiant, tenant, identité minimale, année/classe visées, statut, auteurs, dates, motif, version et lien unique vers l’élève/inscription/affectation résultant de la conversion ;
- pièces chiffrées, métadonnées et table d’audit append-only ;
- contraintes composites tenant, index des files de dossiers et unicité de conversion.

Le modèle `AcademicClass` ne fournit pas de cycle/niveau normalisé séparé; la configuration doit donc référencer les classes/années existantes du même tenant, à moins qu’un modèle académique plus précis ne soit démontré. Les champs de candidature doivent provenir d’un catalogue autorisé et stocker les extensions dans un JSON validé, pas dans des colonnes arbitraires générées par le client.

Le support PostgreSQL nécessite une vérification supplémentaire avant de figer la migration : `latest_postgresql_schema()` construit le schéma courant depuis les migrations SQLite puis traduit les DDL; l’initialiseur PostgreSQL a un numéro de schéma attendu et un chemin spécial de mise à niveau `090 → 091`. L’ajout de `092` exige de mettre à jour ce contrat et de prendre en charge explicitement un schéma déjà à `091`, sans toucher à une instance existante pendant les tests. Les déclencheurs SQLite doivent rester traduisibles par le mécanisme PostgreSQL. Les preuves seront générées à partir de schémas jetables/in-memory uniquement.

Rollback proposé : migration additive; supprimer les objets `092` uniquement dans une base de test jetable. Pour les environnements ayant déjà reçu la migration, le rollback applicatif doit désactiver la fonctionnalité sans supprimer les candidatures ou pièces; aucune suppression automatique de données sensibles ne sera prévue.

## 5. Routes, services et interface prévus

Noms indicatifs, à confirmer par les conventions de route observées avant création :

- `/admissions/policy` : lire/modifier la politique tenant par ADMIN/DIRECTION habilité;
- `/admissions/applications` : créer, lister avec filtre/pagination et lire une candidature selon permission;
- `/admissions/applications/{id}` : modifier un brouillon et consulter l’historique autorisé;
- `/admissions/applications/{id}/submit`, `/review`, `/complements`, `/prepare-decision`, `/accept`, `/refuse`, `/cancel`, `/expire` : commandes explicites, protégées et auditées;
- `/admissions/applications/{id}/documents` et `/{document_id}/download` : pièces privées, vérification, remplacement/archivage et contrôle tenant;
- `/admissions/applications/{id}/convert` : conversion contrôlée, transactionnelle, idempotente.

Les use cases doivent garder les règles métier hors des handlers FastAPI. Les messages distingueront erreurs de statut/version, absence de ressource dans le tenant, permissions insuffisantes et dépendance de chiffrement absente. Aucun email/SMS ne sera déclaré envoyé sans connecteur configuré et preuve de délivrance.

L’interface pourra être un module “Admissions” avec file filtrable par état, formulaire progressif, pièces avec statut de vérification, demandes de compléments, panneau de décision pour direction et conversion explicitement confirmée. Les actions ne seront montrées qu’aux rôles concernés, avec états de chargement, erreur, liste vide et navigation clavier.

## 6. Risques ciblés et mesures

| Risque | Niveau | Mesure avant livraison |
|---|---|---|
| Conversion partielle entre élève, inscription, affectation et candidature | Élevé | Une seule transaction avec contrôles tenant/version et audit; tester les échecs après chaque étape et le rejeu. |
| Pièces accessibles entre tenants ou via ID deviné | Élevé | Tenant et application inclus dans toutes les lectures/téléchargements; AAD AES-GCM inclut tenant/application/document/version; tests négatifs directs. |
| Rôle SECRETARIAT acquiert des droits par défaut excessifs | Élevé | Permissions minimales par rôle; accept/refuse/convert exclusivement direction/admin; tests d’endpoints pour les huit rôles. |
| Fusion erronée avec un élève homonyme | Élevé | Aucun merge automatique par nom; résolution explicite à partir d’un identifiant fiable et revue autorisée en cas d’ambiguïté. |
| Évolution de schéma casse PostgreSQL ou SQLite | Élevé | Migration additive, traduction des DDL, tests d’une base isolée fraîche et scénario de compatibilité d’un schéma 091 simulé. |
| Configuration client autorise un format dangereux ou une taille excessive | Élevé | Formats autorisés par une whitelist système stricte; taille configurée sous un plafond système; vérification de signature et du contenu côté serveur. |
| Échéances ou expiration ambiguës/non exécutées | Moyen | Dates de politique versionnées; expiration seulement si explicitement activée; job réel ou commande administrative idempotente documentée, jamais une expiration fictive. |
| Champs de candidature exposent trop de données personnelles | Moyen | Catalogue minimal et scopes API; tests de réponses et journaux sans contenu de pièce ni secret. |
| Workspace dirty et PostgreSQL actif inconnu | Élevé | Éditer les fichiers nécessaires sans reset; essais exclusivement sur bases temporaires; ne pas arrêter les processus existants. |

## 7. Tests à préparer

- Tests de domaine pour toutes les transitions autorisées et interdites, statuts terminaux, motif de refus et version concurrente.
- Tests de use case pour permissions, tenant, complément, document vérifié, acceptation/refus, doublons et expiration configurée.
- Tests repositories/migration sur `:memory:` ou `tmp_path`, y compris contraintes composites tenant, audit append-only, intégrité AES-GCM, limite et rejeu.
- Tests API directs avec ADMIN, DIRECTION, SECRETARIAT, PROF, ACCOUNTANT, CASHIER, PARENT et STUDENT; vérifier en particulier les refus de décision/conversion du secrétariat sans permission et les accès croisés tenant.
- Tests transactionnels de conversion avec failpoints sur création élève, inscription, affectation et marquage de candidature; vérifier rollback complet puis retry idempotent.
- Tests frontend des parcours secrétariat/direction, états incomplet/erreur/chargement, contrôles de permissions visibles et formulaire adaptatif; ne pas appeler ces tests un E2E navigateur complet.
- Build, lint, typage et régression ciblée; séparer clairement les défauts préexistants des défauts introduits. Aucun test contre `edunova/audit.sqlite3` ou les bases persistantes.

## Conclusion B0

Les composants réutilisables sont l’identité élève, les inscriptions/affectations atomiques, le contexte tenant, la vérification de permissions, le chiffrement AES-GCM et les audits append-only. Les adaptations à risque sont identifiées et peuvent être réalisées de façon additive : nouveau domaine de candidature, pièces tenant-scopées distinctes, permissions explicites et primitive transactionnelle de conversion.

**Aucune contradiction avec CM-2G ni nécessité de toucher aux données existantes n’a été identifiée.** La principale contrainte de migration est la mise à niveau PostgreSQL `091 → 092`; elle sera traitée et testée sur un schéma jetable, sans lancer de migration sur une base utilisateur. B0 ne modifie pas de code fonctionnel. L’implémentation B1–B7 peut se poursuivre conformément à la mission.
