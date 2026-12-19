# Lot 24 — Workflow des évaluations et raccordement aux politiques académiques

Date : 17 décembre 2026  
Branche : `dev/edunova-completion-2026-12-14`  
Migration ajoutée : `079_assessment_workflow_audit`

## 1. Livré

- Cycle d'évaluation : brouillon, soumission à la Direction, demande de correction, approbation/publication, clôture.
- La soumission est refusée lorsqu'aucune note n'a été saisie.
- Le professeur ne peut soumettre que ses propres évaluations ; la publication, le retour pour correction et la clôture sont réservés à ADMIN/DIRECTION.
- Les transitions sont protégées par un verrou transactionnel SQLite (`BEGIN IMMEDIATE`) et un numéro de version optimiste.
- Les transitions sont consignées dans `assessment_workflow_audit` ; les corrections dans `assessment_grade_audit`.
- Les deux journaux sont append-only au niveau SQL (UPDATE/DELETE rejetés par triggers).
- Une correction de note exige un motif, une version attendue, une évaluation non publiée et un contrôle du barème. L'ancienne et la nouvelle valeur, le feedback, l'acteur, l'heure et les versions sont conservés.
- Les notes ne peuvent plus être ajoutées après soumission ; elles ne peuvent pas être corrigées après publication.
- Les routes exposées sont :
  - `POST /assessments/{id}/submit`
  - `POST /assessments/{id}/publish`
  - `POST /assessments/{id}/request-changes`
  - `POST /assessments/{id}/close`
  - `PUT /assessments/{id}/grades/{student_id}`
  - `GET /assessments/{id}/grades/{student_id}/audit`
  - `GET /assessments/{id}/workflow-audit`

## 2. Politique académique effective

Le cahier de notes résout désormais la politique active selon la priorité existante : niveau/classe, année scolaire, puis école, à la date de début de la période active. Chaque évaluation conserve également son instantané de politique (identifiant, version, mode, échelle, arrondi et paramètres utiles) dans `assessments`.

- L'échelle de notation et la précision d'arrondi proviennent de l'instantané de politique enregistré lors de la création de l'évaluation, et non d'une politique qui aurait été modifiée ensuite.
- L'API retourne l'identifiant/version de la politique, le mode, l'échelle et indique explicitement si un fallback historique sur 20 a été utilisé.
- Le résultat contient la moyenne sur l'échelle de la politique et conserve le champ de compatibilité `average_out_of_20`.
- Si plusieurs évaluations d'une période portent des versions différentes de politique, le calcul est bloqué (409) au lieu de mélanger silencieusement des barèmes historiques.
- Le mode `COMPETENCY` ne produit pas une moyenne numérique artificielle : la saisie numérique et le résumé numérique répondent 422 et attendent le futur moteur de maîtrise par compétences.
- Le mode `HYBRID` conserve le calcul numérique pour le volet numérique ; le moteur de niveaux de compétence n'est pas encore connecté.

## 3. Analyse comparative : États-Unis et Chine

Cette comparaison concerne les principes de gestion de l'évaluation et de communication des résultats, pas une prétendue norme unique pour tous les établissements de ces pays.

### États-Unis

Le système est décentralisé : les États et districts définissent leurs standards et une part importante des modalités de notation. Les report cards institutionnels annuels sous ESSA rendent compte notamment des performances, de la progression, des taux de diplomation, de l'assiduité et d'autres indicateurs ; ils doivent être compréhensibles, accessibles et présentés de façon cohérente. Ces rapports publics ne doivent pas être confondus avec le bulletin individuel de l'élève.

Références :
- U.S. Department of Education, State and Local Report Card Guidance (2025) : https://www.ed.gov/media/document/report-card-guidance-2025-109244.pdf
- U.S. Department of Education, State and Local Report Card Resource Library : https://www.ed.gov/teaching-and-administration/lead-and-manage-my-school/state-support-network/ssn-resources/state-and-local-report-card-resource-library
- NCES, différences entre NAEP et évaluations d'État : https://nces.ed.gov/nationsreportcard/state/state_differences.aspx

### Chine

Les textes nationaux consultés pour l'enseignement obligatoire insistent sur l'évaluation formative et globale, la limitation de la fréquence des examens, l'utilisation diagnostique des résultats et le développement de dimensions multiples. La notification ministérielle de 2021 prévoit notamment des évaluations de fin de semestre en primaire/collège, des niveaux de résultats généralement répartis en 4 à 5 catégories, l'absence de classement public des résultats individuels, ainsi que le recours à l'observation en classe, aux travaux, à la pratique, aux présentations et à l'analyse numérique/IA.

Références :
- Ministère chinois de l'Éducation, avis sur la gestion des examens dans l'enseignement obligatoire (30 août 2021) : https://www.moe.gov.cn/srcsite/A06/s3321/202108/t20210830_555640.html
- Ministère chinois de l'Éducation et cinq autres organismes, guide d'évaluation de la qualité de l'enseignement obligatoire (2021) : https://www.moe.gov.cn/srcsite/A06/s3321/202103/t20210317_520238.html

### Décisions de conception pour EduNova

1. Ne pas imposer un barème unique à tous les tenants, cycles, niveaux ou options.
2. Séparer les bulletins individuels, les tableaux de bord de l'établissement et les rapports de performance agrégés.
3. Permettre des profils numériques, par compétences et hybrides, versionnés et applicables par périmètre.
4. Conserver le modèle congolais des humanités (périodes, examens, semestres, maxima par branche, synthèse et décision) comme profil métier configurable, pas comme structure mondiale codée en dur.
5. Permettre à un établissement d'activer ou non le classement selon son cycle et ses règles ; ne jamais exposer un classement public par défaut.
6. Conserver les évaluations pratiques, projets, observations et appréciations comme types de preuves à intégrer au futur moteur par compétences.
7. Ajouter des indicateurs d'assiduité, de progression et de développement dans les vues de suivi, sans les fusionner automatiquement avec la moyenne scolaire.
8. Garder les analyses IA au service du diagnostic et de l'accompagnement ; l'IA ne doit jamais modifier une note, valider une délibération ou prendre une décision certificative sans acteur habilité.

## 4. Limites non masquées

- Le workflow de soumission et publication est livré côté backend, mais aucune interface frontend de cahier de notes n'est encore branchée à ces actions.
- La saisie en lot atomique pour toute une classe n'est pas encore disponible.
- Les statuts de notes ABSENT, EXEMPT, NON_RENDU et DISPENSE, avec leur politique de calcul, restent à modéliser. Une note absente n'est donc pas encore automatiquement interprétée comme zéro ou comme dispense.
- Les évaluations par compétences et les grilles critériées ne sont pas encore persistées dans le registre.
- La moyenne du registre reste un résultat de travail ; elle n'alimente pas encore le dossier académique officiel, la délibération ou le bulletin snapshoté.
- Le calcul des périodes vers semestres, les maxima par branche, le repêchage et le classement doivent être déterminés à partir de la politique versionnée et du profil de structure scolaire.
- Les politiques existantes ne définissent pas encore la répartition des poids par famille d'évaluation ; le poids est encore porté individuellement par chaque évaluation.

## 5. Vérifications

- Migrations 078/079 et idempotence de la migration 079 : tests ciblés.
- Isolation tenant, unicité et contraintes de maximum : tests existants.
- Workflow versionné, correction auditée, refus de soumission sans note et append-only : tests unitaires.
- Agrégation avec échelle configurable et précision d'arrondi : tests unitaires.
- API de création d'évaluation et contrôle d'affectation enseignant : tests HTTP.
- Exécution élargie avant l'ajout des instantanés de politique : **76 tests réussis**.
- Après ajout des instantanés et du contrôle de cohérence des versions : **16 tests ciblés réussis**, couvrant migration, dépôt, agrégation et API d'évaluation.
- Ruff sans erreur sur les fichiers Python du lot ; import FastAPI réussi avec 44 routes ; `git diff --check` réussi (avertissements Git de normalisation LF/CRLF sur le worktree préexistant uniquement).

Les tests de ce lot ont utilisé des bases SQLite en mémoire. Toutefois, la métadonnée de `edunova.db` (taille/date de modification) a changé pendant la fenêtre de travail ; l'origine de ce changement n'a pas été établie. Cette base n'a pas été ouverte, restaurée ou modifiée volontairement par les opérations de ce lot après détection. Son état interne doit être considéré comme non vérifié jusqu'à un audit séparé, sans migration supplémentaire. Les autres bases protégées contrôlées n'ont pas changé. Aucun commit, push ou déploiement effectué.
