# Phase 4 — Emploi du temps : première tranche verticale

Date : 14 décembre 2026
Branche : `dev/edunova-completion-2026-12-14`
Migration : `056`

## Périmètre livré

Cette tranche introduit un module d'emploi du temps centré sur les séances datées. Elle ne remplace pas les référentiels académiques existants : les séances référencent les classes, options, matières, années scolaires et affectations enseignants déjà gérées par EduNova.

### Modèle et persistance

- `timetable_sessions` : séance datée, heure locale, classe, option/groupe facultatif, matière, enseignant, année scolaire, salle facultative, statut et version.
- `timetable_session_events` : journal append-only de création et publication.
- Clés étrangères tenant-scoped vers classes, matières, années et affectations enseignants.
- Validation SQL des bornes de l'année scolaire, de l'appartenance d'une option à la classe, de la matière autorisée et de l'affectation active de l'enseignant.
- Index pour les recherches par date/classe, enseignant et salle.

### Cycle couvert

- Création en `DRAFT`.
- Publication explicite en `PUBLISHED`.
- Un brouillon n'occupe pas de créneau et n'est pas visible dans le planning enseignant.
- La publication est exécutée dans une transaction SQLite `BEGIN IMMEDIATE` et vérifie atomiquement les chevauchements.

### Règles de conflits

Pour une même date et des plages horaires qui se chevauchent, la publication est refusée en cas de conflit de :
- classe ; une séance pour toute la classe entre en conflit avec n'importe quel groupe, tandis que deux options distinctes peuvent être parallèles ;
- enseignant ;
- salle (comparaison insensible à la casse et aux espaces périphériques).

Les séances déjà publiées, tenues ou clôturées participent à la détection. Les brouillons, séances reportées et annulées ne réservent pas de ressource.

### API

- `POST /timetable/sessions` — créer un brouillon (ADMIN, DIRECTION).
- `POST /timetable/sessions/{id}/publish` — publier (ADMIN, DIRECTION).
- `GET /timetable/sessions` — lister dans le tenant (ADMIN, DIRECTION), avec filtres et pagination bornée (100 par défaut, maximum 200).
- `GET /timetable/sessions/mine` — planning de l'enseignant connecté (PROF, TEACHER), sans brouillons, avec pagination bornée.
- `GET /timetable/class-options?academic_class_id=...` — options actives de la classe (ADMIN, DIRECTION).

Tous les accès sont bornés au tenant extrait du contexte serveur. Les routes de gestion reposent sur le rôle du membership actif.

### Interface

- Nouvelle page `/app/timetable`.
- Formulaire de planification avec classe, option/groupe, affectation, année, date, heures et salle.
- Vue des séances, filtres par période et publication des brouillons.
- Vue enseignant limitée à ses propres séances publiées.
- Navigation et garde de rôle : ADMIN, DIRECTION, PROF et TEACHER.

## Vérifications

- Tests d'intégration backend ciblés : 8 réussis.
- Ruff : réussi sur les fichiers modifiés.
- Mypy : aucun problème sur 20 fichiers sources.
- Frontend lint : 0 avertissement, 0 erreur.
- TypeScript : réussi.
- Frontend Vitest : 223 tests réussis / 48 fichiers.

## Limites assumées de cette tranche

Ce n'est pas encore un emploi du temps complet pour production. Restent à réaliser :
1. modification et déplacement d'une séance avec contrôle de version optimiste ;
2. transitions `HELD`, `POSTPONED`, `CANCELLED`, `CLOSED` avec motif obligatoire et journalisation ;
3. modèles hebdomadaires/récurrence et génération de séances datées ;
4. vues calendrier semaine/jour, impression et export PDF/Excel ;
5. accès parent/élève aux séances publiées des classes auxquelles ils sont effectivement rattachés ;
6. notifications en cas de publication ou changement ;
7. tests de concurrence multi-connexion sur une base SQLite fichier, plus test d'isolation inter-tenant dédié ;
8. audit UX avec utilisateurs d'établissements pilotes.

La migration 056 n'a pas été appliquée aux bases locales existantes pendant ce travail. Elle sera appliquée par le mécanisme de migration habituel au prochain démarrage sur une base de développement compatible. Aucune base utilisateur n'a été modifiée.

## Décision d'architecture

Le module reste un sous-domaine autonome : il consomme les identifiants et contrats académiques existants, sans posséder les classes, options, matières, années ni affectations. Le journal d'événements est append-only. Les vérifications de conflits et la transition de publication sont atomiques pour éviter les doubles réservations lors de publications concurrentes.
