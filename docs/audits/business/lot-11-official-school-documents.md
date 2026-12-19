# Lot 11 — Documents officiels et registre d’émission

Date : 15 décembre 2026
Périmètre : API, génération PDF, persistance, sécurité, interface du dossier élève.

## Objectif

Permettre à l’administration de produire et retrouver des documents scolaires à partir des données réellement présentes dans EduNova, avec numérotation, traçabilité et conservation de la version émise.

## Livré

- Émission de deux modèles : attestation d’inscription et certificat de scolarité.
- Données issues du profil de l’établissement, de l’élève, de sa classe, de son année scolaire et de son inscription active.
- Refus d’émission si le profil de l’établissement est absent, si l’élève n’existe pas dans le tenant, si aucune inscription active n’est trouvée ou si des champs requis sont manquants.
- Numérotation séquentielle par établissement et année scolaire, commune aux types de documents, allouée dans une transaction SQLite BEGIN IMMEDIATE.
- PDF conservé avec instantané des données, version du modèle et empreinte SHA-256.
- PDF et instantané chiffrés avec AES-256-GCM, nonces aléatoires de 96 bits et données associées incluant tenant, élève, document et version de clé.
- Vérification de l’empreinte après déchiffrement ; réponse 503 en cas de clé manquante/invalide ou d’échec d’intégrité.
- Registre des émissions consultable et téléchargement protégé par authentification, rôle et tenant.
- Enregistrements append-only : triggers SQLite empêchent mise à jour et suppression.
- Chronologie du dossier élève enrichie par les événements d’émission des documents officiels.
- Interface intégrée au dossier élève pour émettre, consulter le registre et télécharger les PDF.

## API

Base : /students/{student_id}/official-documents
- GET : liste du registre pour l’élève.
- POST : émet un document ; document_type accepte ENROLLMENT_CERTIFICATE ou SCHOOLING_CERTIFICATE.
- GET /{document_id}/download : téléchargement PDF.

Accès actuel : rôles existants ADMIN et DIRECTION. Aucun rôle secrétariat n’a été inventé, car le modèle d’autorisations ne le définit pas.

## Migration et données

- Migration additive : 063.
- Elle crée uniquement la table du registre et ses index/triggers.
- Migration testée sur les bases SQLite en mémoire via les tests.
- Migration 063 non appliquée aux bases persistantes edunova.db ou .local-data.
- Aucun fichier de base de données persistant n’a été modifié.

## Tests

- Backend ciblé : 56 tests passés (émission, téléchargement, séquence, immutabilité, contrôle de rôle, isolation tenant, chronologie, refus sans clé et tests élèves associés).
- Frontend : 254 tests passés sur 52 fichiers.
- Oxlint : 0 avertissement, 0 erreur.
- Build frontend : TypeScript validé, 819 modules transformés, build Vite réussi.
- Python compileall et git diff --check : réussis (avertissements Git non bloquants de normalisation LF/CRLF sur des fichiers déjà modifiés).

## Limites connues

- Les PDF sont des modèles administratifs générés ; ils doivent être contrôlés, signés et cachetés par l’établissement selon ses procédures.
- Aucun nom de signataire, signature électronique, cachet ou sceau n’est encore géré.
- Aucun workflow de demande, validation ou refus par le secrétariat n’est encore livré.
- Aucun rôle SECRETARIAT n’est défini dans le modèle actuel.
- Les modèles n’affirment pas une présence régulière : ils attestent uniquement l’existence d’une inscription active dans les données EduNova.
- Le rendu PDF utilise les polices standard FPDF avec translittération des caractères non Latin-1 ; une police Unicode institutionnelle et un modèle graphique personnalisable restent à intégrer.
- La rotation de clé et le chiffrement multi-version ne sont pas automatisés. La clé EDUNOVA_DOCUMENT_ENCRYPTION_KEY doit être sauvegardée séparément des bases ; sa perte rend les PDF et instantanés irrécupérables.
- Le registre et les PDF restent dans SQLite ; un stockage objet privé sera préférable à plus grande échelle.

## Fichiers principaux

- src/infrastructure/persistence/migrations/versions/migration_063_issued_school_documents.py
- src/infrastructure/rendering/official_school_document_renderer.py
- src/infrastructure/repositories/sqlite_issued_school_document_repository.py
- src/presentation/api/routes/issued_school_documents.py
- src/presentation/api/schemas/issued_school_document.py
- frontend/src/features/students/components/OfficialSchoolDocumentsPanel.tsx
- frontend/src/features/students/services/issued-school-documents.service.ts
- tests/integration/test_issued_school_documents_http.py

## Suite recommandée

Lot 12 : demandes administratives de documents, file de traitement du secrétariat, validation par les rôles autorisés, émission depuis une demande et annulation tracée sans réutilisation des numéros. Avant d’ajouter un rôle secrétariat, définir son périmètre, ses permissions et son processus d’affectation dans le modèle de membership.