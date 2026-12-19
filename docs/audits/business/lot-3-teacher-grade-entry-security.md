# Lot 3 — sécurisation de la saisie des résultats par les enseignants

Date : 15 décembre 2026  
Branche : `dev/edunova-completion-2026-12-14`

## Objectif de cette tranche

Préparer l'ouverture contrôlée de la saisie des résultats aux enseignants affectés, sans leur donner les droits de validation ou de correction réservés à l'administration.

## Changements

- L'écriture d'un résultat par matière accepte désormais les rôles actifs du tenant `ADMIN`, `PROF` et `TEACHER`.
- Pour un enseignant, l'identité de l'acteur provient exclusivement du JWT et le cas d'usage vérifie l'affectation active de cet enseignant à l'élève, à la matière et à la période.
- Un enseignant non affecté reçoit HTTP 403 ; il ne peut pas contourner la règle en fournissant un identifiant d'enseignant dans le payload HTTP.
- L'acteur est ajouté à l'historique immuable du dossier lors de l'ajout du résultat.
- L'alias de rôle `TEACHER` est normalisé comme `PROF` dans `require_role`, côté rôle autorisé et côté membership actif.
- La création d'un dossier académique, sa validation, sa correction et la consultation du dossier restent inchangées et ne sont pas ouvertes aux enseignants.

## Limites fonctionnelles non masquées

Cette tranche n'est pas encore un carnet de notes complet :

- Le modèle actuel stocke une moyenne par matière et par période ; il ne persiste pas les interrogations, devoirs ou examens individuels.
- Le dossier académique doit déjà exister avant l'ajout d'une moyenne. Son initialisation n'a pas encore de parcours UI complet.
- Le résultat d'une matière ne peut être ajouté qu'une fois dans un dossier DRAFT. Le mécanisme de correction reste administratif.
- Le portail enseignant reste en lecture seule ; la liste des élèves, le choix de période et l'écran de saisie seront réalisés dans une tranche suivante, après définition du flux d'initialisation des dossiers et des règles de correction.

Aucune table ni migration n'a été ajoutée. Aucune base de données existante n'a été modifiée manuellement.

## Vérifications

- `test_teacher_assignment_http.py` + `test_attendance_bulk_http.py` + `test_academic_record_http_sqlite.py` + `test_add_subject_result.py` : 49 tests passés, 2 avertissements de dépréciation non bloquants.
- Frontend : 236 tests passés sur 49 fichiers.
- Oxlint : 0 avertissement, 0 erreur sur 138 fichiers.
- TypeScript et build Vite : réussis (804 modules transformés ; bundle initial 334,99 kB / 105,77 kB gzip).
- Ruff : aucune erreur sur les fichiers Python modifiés dans cette tranche.
- Mypy : aucune erreur sur les quatre modules applicatifs/API vérifiés.
- `git diff --check` : réussi.
- Deux avertissements de dépréciation non bloquants subsistent dans les dépendances de télémétrie et de TestClient.

Aucun commit, push ou déploiement effectué.
