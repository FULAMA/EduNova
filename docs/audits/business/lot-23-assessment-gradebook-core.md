# Lot 23 — registre d'évaluations individuelles et agrégation provisoire

Date : 17 décembre 2026  
Branche : `dev/edunova-completion-2026-12-14`

## Objectif

Ajouter un vrai registre de contrôles individuels (interrogations, devoirs, tests, examens, oral, pratique, projet) sans remplacer ni casser le modèle historique des moyennes par matière/période.

## Livré

- Migration 078 : tables tenant-scoped `assessments` et `assessment_grades`.
- Chaque évaluation est liée à un tenant, une année, une période, une classe, une matière et un enseignant responsable.
- Le professeur connecté ne peut créer une évaluation que pour sa propre affectation active. ADMIN/DIRECTION peuvent créer pour un professeur explicitement affecté.
- La date d'évaluation doit être comprise dans la période active correspondante.
- Le serveur ignore tout identifiant d'enseignant envoyé par un professeur ; il utilise l'identité authentifiée.
- La saisie d'une note vérifie l'appartenance de l'élève au roster actif de la classe, le propriétaire/affectation de l'évaluation, son état DRAFT et le maximum autorisé.
- Les notes sont uniques par élève et évaluation ; les tentatives de doublon sont rejetées.
- Les contraintes SQL et triggers empêchent les notes supérieures au maximum même si un appel contourne la validation applicative.
- Route de consultation des évaluations, route de saisie individuelle, route de consultation des notes.
- Résumé du cahier de notes : moyenne pondérée normalisée sur 20, nombre de notes saisies, couverture et indicateur provisoire.
- Les notes manquantes sont exclues du calcul et signalées par le taux de couverture ; elles ne sont jamais transformées en zéro.
- Les enseignants ne voient que les évaluations dont ils sont responsables, dans le tenant courant et sur leur affectation exacte.
- L'entité historique `Assessment` utilisée par le calculateur legacy a été conservée ; la nouvelle définition persistée utilise `AssessmentDefinition`.

## Règle d'agrégation actuelle

Pour chaque évaluation notée :

`note_normalisée = (note_obtenue / maximum) × 20`

La moyenne provisoire est la moyenne pondérée des seules évaluations ayant une note :

`moyenne = Σ(note_normalisée × poids) / Σ(poids)`

Ce calcul est un aperçu du cahier de notes, pas encore la moyenne officielle du bulletin. Les pondérations, familles d'évaluations, règles de manque, arrondis et consolidation officielle doivent être validés dans le profil de politique de l'établissement avant le branchement au dossier académique et à la délibération.

## Limites non masquées

- Le workflow de publication/fermeture des évaluations n'est pas encore livré ; les évaluations créées restent DRAFT.
- La correction de notes avec motif, version et audit dédié n'est pas encore livrée.
- Le batch atomique de saisie de toute une classe n'est pas encore livré.
- Le résumé calculé n'alimente pas encore `student_academic_records`, les délibérations ni les bulletins. Il reste explicitement provisoire.
- Les barèmes de compétences, grilles critériées et appréciations qualitatives restent à implémenter.
- Les contrôles métier d'existence de classe/matière/année pour les rôles de Direction doivent être complétés au-delà du contrôle de période et de l'affectation du professeur responsable.

## Vérifications

- Migration 078 : 3 tests réussis (isolation tenant, unicité et contrôle SQL du maximum).
- Agrégation : 4 tests réussis (pondération, notes manquantes, statut provisoire, rejet hors barème).
- API HTTP : 2 tests réussis (création enseignant affecté, refus sans affectation).
- Suite ciblée complète après les derniers contrôles d'affectation et de cloisonnement : 59 tests réussis (migrations, agrégation, création HTTP d'évaluations, affectations enseignants, dossiers académiques et API).
- Ruff : réussi sur les fichiers Python du lot.
- Import de l'application FastAPI : réussi.

Aucune base persistante n'a été migrée ou modifiée manuellement. Le test de migration utilise SQLite isolé en mémoire. Aucun commit, push ou déploiement effectué.
