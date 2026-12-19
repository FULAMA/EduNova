# Lot 8 — Fiche administrative individuelle

Date : 15 décembre 2026

## Objectif

Rendre modifiables les informations d'identité et de contact du dossier élève, tout en limitant l'exposition des données personnelles aux rôles qui gèrent réellement le répertoire scolaire.

## Fonctionnalités livrées

- Affichage du matricule scolaire, du téléphone, de l'e-mail et du statut administratif sur la fiche individuelle.
- Formulaire d'édition pour le prénom, le nom, l'e-mail, le téléphone et le matricule.
- Validation côté navigateur et validation métier côté API.
- Détection des conflits de matricule avec retour explicite à l'utilisateur.
- Confirmation de sauvegarde et gestion des erreurs 403/409.
- La mise à jour des métadonnées ne peut pas modifier le statut métier ; les transitions passent toujours par les actions de cycle de vie dédiées.

## Protection des données

- Le répertoire financier standard conserve une réponse de synthèse sans numéro de téléphone.
- Un endpoint de profil dédié expose le téléphone uniquement à ADMIN et DIRECTION.
- La mise à jour reste limitée à ADMIN et DIRECTION.
- L'isolation par tenant est conservée.
- Les comptes CASHIER ne peuvent pas consulter le profil privé.

## Validation

- Backend ciblé : 38 tests réussis sur les routes étudiants et cycle de vie.
- Frontend : 250 tests réussis sur 50 fichiers.
- Oxlint : 0 avertissement, 0 erreur.
- TypeScript et build Vite : réussis (810 modules transformés).
- Deux avertissements de dépréciation dans les dépendances de test backend (OpenTelemetry et Starlette/httpx), sans échec.

## Limites restantes

- Pas encore de gestion des responsables légaux et de leurs coordonnées propres.
- Pas encore de pièces justificatives, d'archivage documentaire ou de chronologie administrative consultable.
- Pas de date de naissance, adresse ou autres attributs personnels ajoutés sans modèle métier et politique de confidentialité définis.
- Les actions de cycle de vie ne sont pas encore regroupées dans l'interface de la fiche.

## Prochaine tranche

Concevoir et livrer la gestion des responsables légaux : contacts indépendants des comptes utilisateurs, relation parent/enfant typée, plusieurs responsables par élève, plusieurs enfants par responsable, rattachement optionnel à un compte parent, contrôle tenant et historique d'audit. Réutiliser le portail parent existant sans créer automatiquement des comptes utilisateurs à partir d'une simple fiche contact.
