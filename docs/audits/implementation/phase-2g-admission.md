# EduNova — Phase 2G-B : workflow d’admission implémenté

**Branche :** `codex/adr-002-003-004-implementation`  
**HEAD de départ et de fin :** `23baf6ec8cd4a2b5b513c68a9503ace74ce03665`  
**Portée :** candidature, décision d’admission et conversion en élève inscrit. La Phase 2G-C n’a pas commencé.

## Résultat fonctionnel

La candidature est un agrégat distinct de `Student`. Elle porte son tenant, les données administratives soumises, l’année et la classe visées, son statut, sa version, ses responsables et le résultat éventuel de conversion. Elle n’est pas visible dans le portail parent ou élève avant conversion.

Le cycle implémenté suit les transitions définies :

`DRAFT → SUBMITTED → UNDER_REVIEW → INCOMPLETE → UNDER_REVIEW → READY_FOR_DECISION → ACCEPTED | REFUSED`

Un brouillon peut être annulé; les candidatures éligibles peuvent expirer seulement si la règle est configurée. Une version attendue protège les changements concurrents. Refus, annulation, décision, résolution d’identité, pièces et conversion produisent des événements d’audit. L’expiration est déclenchée par une commande d’administration; aucun ordonnanceur n’a été ajouté.

ADMIN/DIRECTION configurent les champs, pièces, années, classes et délais. SECRETARIAT crée et suit les dossiers, collecte/vérifie les pièces, demande un complément et prépare la décision. Ses permissions par défaut n’incluent pas l’acceptation, le refus ou la conversion. La protection est vérifiée par l’API; masquer un bouton n’est pas considéré comme une autorisation.

Les pièces de candidature sont conservées dans des tables séparées, avec tenant et candidature obligatoires. Le contenu est chiffré AES-GCM au moyen de `EDUNOVA_DOCUMENT_ENCRYPTION_KEY`; la signature PDF/JPEG/PNG, la catégorie, le type déclaré et la limite de politique sont contrôlés côté serveur, sous un plafond de 5 Mo. Le nom de stockage est généré côté serveur. Les téléchargements passent par une route privée et sont audités. Une pièce remplacée reste dans l’historique et n’est plus téléchargeable comme pièce active.

La conversion exige une candidature acceptée et une résolution explicite de l’identité. La création de l’élève, de l’inscription, de l’affectation et le marquage de la candidature partagent une transaction. Une référence déjà convertie rend le rejeu idempotent. Une ressemblance de noms ne déclenche aucune fusion automatique; créer un nouvel élève demande un motif explicite.

## Interface et routes

La page Admissions fournit la configuration, une liste filtrée et paginée, les formulaires de candidature, pièces, historique, compléments, préparation de décision, décision motivée et conversion. Les années/classes proposées à un candidat sont limitées par la politique du tenant. Les messages préviennent que courriel et SMS ne sont pas configurés.

Routes ajoutées sous `/admissions` :

- `GET/PUT /policy`, `GET /options`;
- `GET/POST /applications`, `GET/PATCH /applications/{id}`;
- `POST /applications/{id}/submit`, `/review`, `/complement`, `/resume-review`, `/prepare-decision`, `/accept`, `/refuse`, `/cancel`, `/resolve-identity`, `/convert`;
- `POST /applications/expire-overdue`;
- `GET /applications/{id}/documents`, `/document-rules`, `/history`;
- `POST /applications/{id}/documents`, `GET /applications/{id}/documents/{document_id}/download`, `POST /applications/{id}/documents/{document_id}/status`.

Les réponses d’accès à une ressource appartenant à un autre tenant sont `404`; les utilisateurs sans permission sont refusés. La conversion renvoie les identifiants de l’élève, de l’inscription et de l’affectation créés.

## Modèles, cas d’usage et migration

- Domaine : `AdmissionApplication`, `AdmissionApplicationStatus`, `AdmissionPolicy`.
- Cas d’usage : `ManageAdmissions`; le repository concentre la validation tenant-scopée, les transitions auditées, les documents chiffrés et la transaction de conversion.
- Migration additive SQLite `092` : politique, candidatures, pièces, audits, contraintes et index; mise à niveau PostgreSQL `091 → 092` et chemin `090 → 091 → 092` ajoutés au générateur/initialiseur existant.
- Aucun script de migration n’a été exécuté sur une base persistante. Le schéma généré et la migration SQLite ont été vérifiés sur données temporaires.

## Permissions et impacts transversaux

Le rôle canonique `SECRETARIAT` a été ajouté aux memberships et aux invitations de personnel. Les valeurs et libellés nécessaires ont été adaptés dans l’administration du personnel. Les droits d’admission sont ajoutés aux permissions par défaut du rôle et à ADMIN/DIRECTION; ils ne donnent pas de droits d’enseignant ou de caisse. Le schéma PostgreSQL des invitations accepte le nouveau rôle.

L’inscription et l’affectation existantes sont réutilisées via une primitive d’écriture sur la connexion de conversion. Le repository élève accepte aussi cette connexion. Le repository de pièces élève expose son chiffreur afin de réutiliser la configuration AES-GCM, sans déplacer les pièces historiques.

Fichiers créés pour l’admission :

- `src/admissions/domain/entities/admission_application.py`, `admission_policy.py` et leurs `__init__.py`;
- `src/admissions/application/interfaces/admission_repository.py`, `src/admissions/application/use_cases/manage_admissions.py` et leurs `__init__.py`;
- `src/infrastructure/persistence/migrations/versions/migration_092_admissions.py`;
- `src/infrastructure/repositories/sqlite_admission_repository.py`;
- `src/presentation/api/routes/admissions.py`, `src/presentation/api/schemas/admission.py`;
- `frontend/src/features/admissions/AdmissionsPage.tsx`, `AdmissionsPage.css`, `admission.service.ts`, `AdmissionsPage.test.tsx`;
- `tests/unit/admissions/domain/test_admission_application.py`, `tests/integration/test_admissions_http.py`;
- `docs/audits/implementation/phase-2g-admission.md`, `phase-2g-b-validation.md`.

Les intégrations et points d’assemblage touchés sont notamment `src/presentation/api/app.py`, `container.py`, `dependencies/__init__.py`, les repositories de membership, permission, invitation RH, élève, inscription et document élève, ainsi que `postgresql_database.py`. L’audit de validation donne l’état du workspace; les changements antérieurs présents avant cette phase ne sont pas réattribués à cette implémentation.

## Limites restantes

- Aucun courriel/SMS, formulaire public d’admission, paiement ni notification externe n’est intégré.
- L’expiration n’est pas automatique; elle requiert une action administrative.
- Les tests UI sont des tests de composant. Il n’y a pas de parcours E2E dans un navigateur.
- Le chemin de mise à niveau PostgreSQL est généré et vérifié au niveau du schéma, mais n’a pas été exécuté contre un serveur PostgreSQL temporaire.
- Plusieurs branches du contrat de test restent à couvrir, notamment refus/annulation/expiration via HTTP, conflits de version en concurrence, conversion refusée pour candidature non acceptée, rapprochement avec un élève existant et certaines pannes de stockage. Voir la matrice dans `phase-2g-b-validation.md`.

