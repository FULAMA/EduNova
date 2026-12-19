# Lot 12 — Workflow des demandes de documents administratifs

Date : 15 décembre 2026
Périmètre : soumission parent/élève, file de traitement, décisions, émission, téléchargement et chronologie.

## Objectif

Faire passer les documents officiels d'une émission manuelle par l'administration à un processus traçable où un parent ou un élève demande le document, l'administration statue, puis le PDF est émis et remis au demandeur.

## Fonctionnalités livrées

- Portail parent : demande d'attestation d'inscription ou de certificat de scolarité pour un enfant actuellement rattaché au compte parent.
- Portail élève : demande pour son propre dossier uniquement, via le lien compte-élève vérifié côté serveur.
- Historique personnel des demandes avec statut, date et motif de refus.
- Portail parent et élève : téléchargement du PDF lorsque le statut est ISSUED.
- File API globale de traitement et liste des demandes depuis le dossier administratif de l'élève.
- Interface de traitement dans le dossier élève : approuver, refuser avec motif obligatoire, puis émettre le PDF.
- Prévention des demandes actives en doublon pour le même demandeur, élève et type de document.
- Traçabilité append-only des actions SUBMITTED, APPROVED, REJECTED et ISSUED.
- Chronologie du dossier élève enrichie des événements de demande, en complément des événements de cycle de vie, responsables, pièces jointes et documents officiels.
- Association de la demande au document émis, avec index unique par tenant et request_id : une demande ne peut produire qu'un seul document.
- Émission et passage à ISSUED réalisés dans la même transaction SQLite ; réémission idempotente renvoie le document existant.

## Cycle de traitement

- PENDING → APPROVED : décision de l'administration.
- PENDING → REJECTED : refus avec justification obligatoire.
- APPROVED → ISSUED : génération et archivage du PDF.
- Les décisions ne peuvent pas être modifiées après traitement.

## Autorisations et sécurité

- Soumission : PARENT ou STUDENT uniquement.
- Parent : rattachement parent-enfant contrôlé à la soumission, à la consultation de l'historique et au téléchargement.
- Élève : association compte-élève contrôlée à la soumission, à la consultation et au téléchargement.
- Traitement et émission : ADMIN et DIRECTION, rôles canoniques existants.
- Isolation tenant appliquée aux demandes, élèves, documents et téléchargements.
- Téléchargements privés, no-store, nosniff, contrôles d'appartenance et vérification AES-GCM/SHA-256 héritée du registre de documents.
- Audit des demandes append-only, protégé par triggers SQLite.

## API ajoutée

- POST /parent-portal/document-requests
- GET /parent-portal/document-requests
- GET /parent-portal/document-requests/{request_id}/download
- POST /me/student/document-requests
- GET /me/student/document-requests
- GET /me/student/document-requests/{request_id}/download
- GET /document-requests?status=PENDING
- GET /students/{student_id}/document-requests
- POST /document-requests/{request_id}/decision
- POST /document-requests/{request_id}/issue

## Migration et données

- Migration additive 064.
- Création de school_document_requests et school_document_request_audit.
- Ajout de request_id à issued_school_documents et index unique partiel.
- Migration exécutée automatiquement dans les bases SQLite en mémoire pendant les tests.
- Migration 064 non appliquée aux bases persistantes edunova.db ou .local-data.
- Aucun fichier de base persistant n'a été modifié.

## Interface

- Composant de traitement intégré au dossier individuel de l'élève.
- Formulaire de demande et suivi intégrés au portail parent et au portail élève.
- Bouton de téléchargement du PDF après émission.
- Chronologie administrative affiche désormais les demandes et les décisions.

## Validation technique

- Backend ciblé : 67 tests passés, couvrant demandes parent/élève, rattachement, refus motivé, approbation, émission idempotente, téléchargement, audit, chronologie, documents officiels et API élèves.
- Frontend : 256 tests passés sur 54 fichiers.
- Oxlint : 0 avertissement, 0 erreur.
- Build frontend : TypeScript validé, 824 modules transformés, build Vite réussi.
- Python compileall et git diff --check réussis.
- Avertissements de dépendances FastAPI/Starlette et normalisation LF/CRLF Git non bloquants.

## Limites restantes

- Aucun rôle SECRETARIAT n'a été créé : seuls ADMIN et DIRECTION peuvent traiter les demandes.
- La file globale existe côté API ; l'interface de traitement est pour l'instant accessible depuis le dossier de chaque élève, pas encore depuis un tableau de bord secrétariat centralisé.
- Pas de notifications e-mail, SMS ou push lors d'une soumission, décision ou émission.
- Pas de délai cible/SLA, d'affectation à un agent ni de mécanisme d'escalade.
- Pas d'annulation de demande par le parent ou l'élève après soumission.
- La clé EDUNOVA_DOCUMENT_ENCRYPTION_KEY reste nécessaire pour l'émission et le téléchargement ; elle doit être configurée et sauvegardée hors base.
- Migration 064 non appliquée aux bases persistantes et aucun déploiement effectué.

## Fichiers principaux

- src/infrastructure/persistence/migrations/versions/migration_064_school_document_requests.py
- src/infrastructure/repositories/sqlite_school_document_request_repository.py
- src/infrastructure/repositories/sqlite_issued_school_document_repository.py
- src/infrastructure/repositories/sqlite_student_document_repository.py
- src/presentation/api/routes/school_document_requests.py
- src/presentation/api/schemas/school_document_request.py
- frontend/src/features/students/components/SchoolDocumentRequestsPanel.tsx
- frontend/src/features/students/components/PortalDocumentRequests.tsx
- frontend/src/features/students/services/school-document-requests.service.ts
- tests/integration/test_school_document_requests_http.py

## Suite recommandée

Lot 13 : centraliser le secrétariat dans une boîte de réception administrative avec filtres, affectation à un agent, notifications internes et tableau de suivi. Avant d'autoriser un rôle SECRETARIAT, formaliser ses permissions par rapport à ADMIN et DIRECTION et les tester explicitement.