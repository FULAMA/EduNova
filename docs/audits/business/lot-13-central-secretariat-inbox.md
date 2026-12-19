# Lot 13 — Boîte centrale du secrétariat

Date : 15 décembre 2026
Branche : `dev/edunova-completion-2026-12-14`
Périmètre : centralisation et recherche des demandes de documents administratifs, pagination, décisions et émission.

## Objectif

Donner à l'administration une vue centrale des demandes parent/élève, sans obliger les agents à ouvrir chaque dossier individuel.

## Fonctionnalités livrées

- Nouvelle page `/app/document-requests`, accessible depuis la navigation sous « Secrétariat ».
- File centrale listant l'élève, le type de document, le demandeur, la date de réception, le statut et les actions possibles.
- Recherche serveur sur le nom complet de l'élève, l'e-mail du demandeur et le motif communiqué.
- Filtres serveur par statut, type de document, date de début et date de fin.
- Pagination serveur par limite et décalage ; limite maximale de 200 lignes par appel, interface de 25 lignes par page.
- Approbation, refus avec motif obligatoire, puis émission du PDF depuis la file centrale.
- Actualisation de la file après chaque décision ou émission.
- Compteurs visibles limités à la page chargée (ils ne prétendent pas représenter les totaux de toute la file).
- Conservation du traitement déjà présent dans le dossier individuel de l'élève et des portails parent/élève.

## API

La route existante `GET /document-requests` accepte maintenant :
- `status` : PENDING, APPROVED, REJECTED, ISSUED.
- `document_type` : ENROLLMENT_CERTIFICATE ou SCHOOLING_CERTIFICATE.
- `search` : nom d'élève, e-mail ou motif.
- `created_from`, `created_to` : bornes temporelles ISO.
- `limit` : 1 à 200, défaut 100.
- `offset` : entier positif ou nul.

La réponse reste une liste JSON afin de préserver la compatibilité des consommateurs existants.

## Autorisations et sécurité

- L'API reste protégée par `require_role("ADMIN", "DIRECTION")`.
- Le frontend reflète les mêmes rôles ; le backend demeure l'autorité.
- Les requêtes SQL restent tenant-scoped ; aucun champ d'affectation ne permet de contourner le périmètre du tenant.
- Paramètres SQL liés, filtres de recherche bornés, pagination bornée.
- Aucun nouveau rôle `SECRETARIAT` introduit sans décision de politique d'accès.
- Aucune migration de base requise.

## Validation

- Backend ciblé `tests/integration/test_school_document_requests_http.py` : **5 tests passés** (workflow existant, filtres, recherche, pagination, validation de limite et refus d'accès parent).
- Frontend : **259 tests passés sur 55 fichiers**.
- Oxlint : **0 avertissement, 0 erreur**.
- Build TypeScript/Vite : réussi, **826 modules transformés**.
- `compileall` Python : réussi.
- `git diff --check` : réussi ; avertissements Git LF/CRLF uniquement.

## Limites et arbitrages

- Pas d'affectation à un agent : aucun modèle de personnel/secrétariat et aucune règle d'habilitation individuelle n'ont été validés.
- Pas de notification interne : aucun mécanisme de notification interne existant n'a été confirmé dans ce périmètre ; aucun faux compteur de notifications n'a été ajouté.
- Pas de SLA ni d'escalade : aucun délai métier officiel n'a été fourni.
- Pas de filtre par année scolaire : le modèle de demande ne stocke pas encore de référence explicite à l'année scolaire pour garantir un filtrage correct.
- Les indicateurs affichés décrivent uniquement la page en cours, pas un total global.
- La clé `EDUNOVA_DOCUMENT_ENCRYPTION_KEY` reste nécessaire à l'émission et au téléchargement des PDF.

## État des données et livraison

- Aucun schéma ni migration modifié.
- Aucune base persistante `edunova.db`, `.local-data/edunova-dev.sqlite3` ou `.local-data/runtime-validation.sqlite3` modifiée par ce lot.
- Une copie de validation dédiée `.local-data/runtime-lot13.sqlite3` a été créée depuis la base de validation précédente ; son `integrity_check` est `ok` et les migrations 061 à 064 ont été appliquées à cette copie uniquement au démarrage de l'API.
- API de validation démarrée sur `127.0.0.1:8029` et frontend Vite sur `127.0.0.1:5176`, tous deux isolés des ports historiques.
- Aucun commit, push ou déploiement effectué.
- Les modifications préexistantes du working tree ont été préservées.

## Mise à niveau — affectation, suivi et notifications internes (15 décembre 2026)

Le périmètre initial de Lot 13 a été prolongé sans créer de rôle `SECRETARIAT` non validé :

- Affectation/réaffectation d'une demande à un membre actif du personnel.
- Date d'échéance facultative ; aucune SLA ou échéance réglementaire n'est inventée.
- Statuts de travail `OPEN`, `IN_PROGRESS`, `COMPLETED`, avec clôture autorisée uniquement lorsque la demande source est `ISSUED` ou `REJECTED`.
- Vue direction `/app/secretariat` et espace agent `/app/my-work` pour consulter et mettre à jour ses propres dossiers affectés.
- Notifications in-app : nouvelle demande pour ADMIN/DIRECTION, affectation pour l'agent, décision et émission pour le demandeur.
- Lecture/écriture des notifications limitée au destinataire ; journal de suivi tenant-scoped.
- Les notifications sont internes à EduNova ; aucun e-mail/SMS externe n'est envoyé automatiquement.

API ajoutées : `GET /secretariat/work-items`, `GET /secretariat/my-work`, `POST /secretariat/requests/{request_id}/assignment`, `POST /secretariat/requests/{request_id}/status`, `GET /secretariat/notifications` et `POST /secretariat/notifications/{notification_id}/read`.

Migration 067 : file de travail, notifications et audit append-only. Tests ciblés dans `tests/integration/test_secretariat_workflow.py`. Le suivi reste distinct du statut métier de la demande ; l'émission PDF conserve son workflow transactionnel existant.
