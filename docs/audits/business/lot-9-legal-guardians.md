# Lot 9 — Responsables légaux et contacts administratifs

Date : 15 décembre 2026  
Branche : `dev/edunova-completion-2026-12-14`

## Objectif métier

Séparer la personne responsable de l'élève de son compte de connexion. Un responsable peut être enregistré sans compte EduNova ; un compte parent ne doit jamais être créé automatiquement à partir d'une simple fiche de contact.

## Modèle livré

- `student_guardians` : identité et coordonnées du responsable, isolées par établissement.
- `student_guardian_relationships` : relation N:M entre élèves et responsables, avec type de relation, contact d'urgence, autorisation de récupération, dates d'effet et état actif/clôturé.
- `student_guardian_audit` : journal append-only des créations, modifications de coordonnées et clôtures. Des triggers SQLite interdisent la modification ou suppression des événements.
- Migration additive `061`. Aucun rattachement historique automatique et aucune migration destructive.

Types de relation : père, mère, tuteur légal, grand-parent, oncle/tante, frère/sœur et autre.

Un responsable peut être associé à plusieurs élèves du même établissement en réutilisant explicitement son `guardian_id`. Une référence d'un autre établissement est refusée.

## API

Sous `/students/{student_id}/guardians` :
- `GET` : liste les relations et conserve les relations clôturées dans l'historique.
- `POST` : crée un responsable ou rattache un responsable existant du même établissement.
- `PUT /{relationship_id}` : modifie les coordonnées du responsable ; le changement est audité pour toutes ses relations.
- `POST /{relationship_id}/end` : clôture la relation sans supprimer le contact ni son historique.

Accès limité à `ADMIN` et `DIRECTION`. Les rôles financiers et les comptes parents ne reçoivent pas ces coordonnées via cette API.

## Interface

La fiche administrative de l'élève affiche un panneau Responsables légaux et contacts :
- ajout d'un responsable ;
- relation typée ;
- contact d'urgence ;
- autorisation de récupération ;
- consultation des relations actives et clôturées ;
- clôture sans suppression.

## Limites restantes / prochaine itération

- Le rattachement d'un compte utilisateur parent reste séparé et n'est pas automatisé ; il devra exiger une invitation/validation explicite et un contrôle de consentement.
- Le backend permet la réutilisation d'un responsable via son identifiant, mais l'interface n'offre pas encore de recherche globale pour sélectionner un responsable déjà enregistré.
- L'interface expose l'ajout, l'édition des coordonnées et la clôture des relations.
- Les pièces justificatives, décisions de garde et restrictions légales ne sont pas collectées à ce stade. Elles nécessitent des règles de confidentialité, de preuve et de conservation distinctes.

## Validation exécutée

- Backend ciblé : `43 passed` sur `test_students_update_http.py` et `test_students_http.py`.
- Frontend : `250 passed` sur 50 fichiers.
- Oxlint : 0 warning, 0 error.
- Build Vite/TypeScript : réussi, 813 modules transformés.
- Les tests backend utilisent des bases en mémoire. La migration 061 n'a pas été appliquée aux bases persistantes de développement ou métier.
- Aucun commit, push ou déploiement réalisé.
