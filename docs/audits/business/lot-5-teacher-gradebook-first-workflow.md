# Lot 5 — premier carnet de notes enseignant

Date : 15 décembre 2026  
Branche : `dev/edunova-completion-2026-12-14`

## Livré

- Consultation des périodes actives de l'année scolaire, uniquement pour une affectation exacte enseignant/classe/matière/année.
- Lecture du carnet de notes d'une classe pour une période, limitée aux élèves actifs affectés à cette classe et à cette année.
- Pour chaque élève, l'API expose uniquement l'état du dossier et le résultat de la matière de l'enseignant connecté.
- Le portail enseignant permet de choisir une période, consulter les statuts et enregistrer une moyenne numérique.
- La sauvegarde réutilise le cas d'usage existant `AddSubjectResult` : l'identité de l'acteur vient du JWT, l'affectation est revérifiée côté serveur, l'échelle et la politique proviennent du snapshot du dossier, et l'historique reste auditable.
- Les moyennes déjà enregistrées sont affichées en lecture seule. Les dossiers validés ne sont pas modifiables par le professeur.
- Les dossiers en mode COMPETENCY ne proposent pas de saisie numérique.

## Limites explicites

- Le carnet n'est pas encore un registre d'évaluations détaillées : il enregistre une moyenne unique par matière et période.
- Un dossier académique absent doit encore être initialisé par ADMIN. Le professeur ne peut ni créer ni valider un dossier.
- Une matière déjà enregistrée ne peut pas être remplacée par le professeur. Le parcours de correction reste administratif.
- Une première saisie collective côté interface est disponible : elle valide tous les champs avant envoi, enregistre les élèves successivement via les endpoints existants, s'arrête à la première erreur et conserve les saisies non confirmées. Ce mécanisme n'est pas une transaction atomique côté serveur ; un endpoint batch transactionnel reste à construire.
- L'import Excel/CSV, les évaluations individuelles (interrogations/devoirs/examens), les barèmes détaillés et les rubriques de compétences restent à construire.
- Les dossiers absents sont signalés à l'enseignant plutôt que créés avec un total de crédits artificiel.

## Vérifications

- API : `tests/integration/test_teacher_assignment_http.py` — 11 tests passés.
- API ciblée combinée : affectations enseignants + dossiers académiques + politiques — 41 tests passés.
- Frontend : 4 tests du portail enseignant passés après ajout de la saisie collective ; suite complète : 244 tests sur 50 fichiers passés.
- TypeScript : réussi.
- Build Vite : réussi, 810 modules transformés.
- Oxlint sur les fichiers du portail : 0 avertissement, 0 erreur.
- Ruff sur la route et le test d'intégration : réussi.
- `git diff --check` : réussi ; seuls des avertissements Git de normalisation LF/CRLF sont affichés.
- Aucun commit, push ou déploiement effectué.
