# Lot 15 — Répertoire central du personnel et des accès

Date : 15 décembre 2026
Branche : `dev/edunova-completion-2026-12-14`

## Objectif

Fournir à l'administration une vue centrale des comptes professionnels rattachés à l'établissement, sans exposer les données d'autres établissements.

## Fonctionnalités livrées

- Nouveau module frontend `/app/staff`, affiché sous « Personnel ».
- Répertoire des adhésions professionnelles : ADMIN, DIRECTION, PROF, ACCOUNTANT et CASHIER.
- Affichage de l'e-mail, de la fonction, du statut d'accès à l'établissement, du statut du compte utilisateur et de l'état de la double authentification.
- Recherche par e-mail.
- Filtres par rôle et statut d'adhésion.
- Pagination serveur : 25 lignes par page côté interface, limite API maximale de 100.
- Compteurs visibles limités à la page chargée, sans prétendre représenter l'effectif global.
- Accès frontend réservé à ADMIN et DIRECTION ; vérification backend identique.

## API

Nouvelle route : `GET /memberships/staff`.

Paramètres :
- `role` : ADMIN, DIRECTION, PROF, ACCOUNTANT ou CASHIER.
- `status` : PENDING, ACTIVE, SUSPENDED ou REVOKED.
- `search` : recherche partielle sur l'e-mail.
- `limit` : 1 à 100, défaut 50.
- `offset` : entier positif ou nul.

Le dépôt joint les tables `memberships` et `users`, et filtre le tenant côté SQL. Aucun hash de mot de passe ni secret d'authentification n'est exposé.

## Tests et qualité

- Backend ciblé (personnel, attribution de rôles, passerelle IA, demandes de documents) : **33 tests réussis**.
- Frontend : **260 tests réussis sur 56 fichiers**.
- Oxlint : **0 avertissement, 0 erreur**.
- Build TypeScript/Vite : réussi, **829 modules transformés**.
- Ruff : réussi.
- Compilation Python : réussie.
- `git diff --check` : réussi ; seuls les avertissements Git de normalisation LF/CRLF restent présents.

## Limites assumées

- Il s'agit d'un répertoire des comptes et adhésions, pas encore d'un dossier RH complet : les noms civils, coordonnées professionnelles, contrats, fonctions détaillées, rémunérations, congés et historique de carrière ne sont pas modélisés.
- Le flux d'invitation et d'acceptation sécurisé n'est pas encore livré.
- La gestion des permissions reste basée sur les rôles canoniques existants ; aucune permission arbitraire personnalisée n'a été ajoutée.
- Les actions de changement de rôle et de statut existent dans les API actuelles mais ne sont pas encore orchestrées depuis ce nouvel écran.
- Aucune notification RH n'a été inventée.

## Données et exécution

- Aucune migration de base de données pour le répertoire initial (Lot 15). Le dossier RH complet et les invitations sont livrés séparément dans Lot 16, migration 065.
- Validation sur la copie isolée `.local-data/runtime-lot14.sqlite3`, intégrité `ok`, migrations 061 à 064.
- API de validation : `http://127.0.0.1:8030`.
- Frontend de validation : `http://127.0.0.1:5177`.
- Vérification HTTP : API 200, page personnel 200, API personnel sans authentification 401.
- Aucune base persistante modifiée.
- Aucun commit, push ou déploiement.
- Branche et HEAD inchangés ; les modifications préexistantes du working tree sont préservées.
