# Lot 7 — Statut administratif dans le registre des élèves

Date : 15 décembre 2026

## Objectif

Aligner le registre administratif, la fiche individuelle et les transitions de cycle de vie sur le statut métier persistant de l'élève. Le booléen historique `active` ne suffit pas à distinguer une suspension d'une diplomation ou d'un retrait.

## Changements

- Le DTO `StudentSummary` expose désormais `status`.
- Le dépôt SQLite lit `lifecycle_status` pour le registre, la fiche individuelle et les listes de classe.
- Le schéma API `StudentSummaryResponse` expose le statut métier.
- Le frontend mappe `ENROLLED`, `SUSPENDED`, `GRADUATED` et `WITHDRAWN` vers des états distincts.
- Le registre affiche « Inscrit », « Suspendu », « Diplômé » et « Retiré », avec des filtres dédiés.
- Les tests d'intégration vérifient que la liste et la fiche individuelle reflètent le même statut après suspension.
- Les tests frontend couvrent le mapping des états terminaux.

## Contrats et sécurité

- Les transitions métier restent portées par le cas d'usage `ChangeStudentStatus`.
- Les transitions sont auditées et limitées aux rôles ADMIN et DIRECTION par les routes existantes.
- Le périmètre tenant est conservé.
- Aucune migration ni écriture sur une base métier n'a été ajoutée dans ce lot.

## Validation

- Backend ciblé : 25 tests réussis sur les modules étudiants et cycle de vie.
- Frontend : 248 tests réussis sur 50 fichiers.
- Oxlint : 0 avertissement, 0 erreur.
- TypeScript et build Vite : réussis (810 modules transformés).
- Deux avertissements de dépréciation dans les dépendances de test backend (OpenTelemetry et Starlette/httpx), sans échec.

## Limites restantes

Ce lot rend le statut métier fiable et visible. Il ne finalise pas encore l'interface de pilotage des transitions (suspension, réactivation, diplomation, retrait) depuis la fiche, ni la gestion complète des contacts légaux, des documents et de l'historique administratif consultable dans le dossier individuel.

## Prochaine tranche

Compléter la fiche administrative individuelle : responsables légaux et coordonnées, pièces justificatives, chronologie des événements administratifs et actions de cycle de vie avec confirmation, motif obligatoire lorsque requis, contrôle de rôle et retour d'état explicite.
