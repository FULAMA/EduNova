# Lot 25 — Consolidation atomique du cahier de notes vers les dossiers académiques

Date : 17 décembre 2026  
Migration : `080_assessment_record_consolidation`

## 1. Flux livré

La Direction ou l'ADMIN peut déclencher la consolidation d'une matière, d'une classe, d'une année et d'une période :

`POST /assessments/gradebook/consolidate`

Corps :
- `academic_class_id`
- `academic_year_id`
- `subject_id`
- `academic_period_id`

Le tenant est toujours issu du contexte d'authentification serveur. Les rôles PROF/TEACHER sont refusés sur cette opération.

Seules les évaluations avec `status IN (PUBLISHED, CLOSED)` et `review_status = APPROVED` sont retenues. Les brouillons et les évaluations soumises non approuvées ne sont jamais intégrés.

## 2. Calcul appliqué

Pour chaque élève ayant au moins une note publiée :
- conversion de chaque note en proportion du maximum de son évaluation ;
- normalisation sur l'échelle du profil académique ;
- moyenne pondérée par le poids de chaque évaluation ;
- exclusion des notes manquantes du numérateur et du dénominateur ;
- calcul et persistance du taux de couverture ;
- coefficient de branche distinct, conservé pour le calcul de la moyenne générale.

Le coefficient de branche est capturé au moment de la saisie de chaque note dans `assessment_grades.subject_coefficient_snapshot`. Les évaluations d'un même élève/matière/période doivent partager ce coefficient. Un changement de coefficient entre évaluations bloque la consolidation. Les anciennes notes dont le coefficient est absent utilisent le coefficient actif comme fallback uniquement si toutes les notes concernées sont historiques ; un mélange de notes historisées et non historisées est bloqué.

Les évaluations et dossiers doivent porter la même version de politique académique. Le mode COMPETENCY ne peut pas être artificiellement converti en moyenne numérique.

## 3. Garanties transactionnelles

- Transaction SQLite `BEGIN IMMEDIATE` au niveau de toute la classe/matière/période.
- Une seule erreur (dossier absent, dossier déjà validé, politique incompatible, affectation historique absente, résultat manuel non synchronisé, coefficient divergent) annule l'ensemble de la consolidation.
- Les affectations ACTIVE et CLOSED sont reconnues afin de conserver les résultats des élèves transférés après la période.
- Une matière saisie manuellement, sans marqueur de synchronisation, n'est jamais écrasée.
- La table `assessment_record_subject_sync` mémorise les évaluations sources, la moyenne, l'échelle, le coefficient, la couverture et la version du dossier.
- Un nouvel appel identique est idempotent : aucun incrément de version, aucune nouvelle ligne d'audit, aucun nouvel événement.
- Une nouvelle évaluation publiée déclenche une réconciliation de la matière à partir de l'ensemble des évaluations publiées, sans additionner une deuxième fois l'ancien résultat.
- `assessment_record_consolidation_audit` est append-only au niveau SQL.
- L'événement versionné `academic.subject_result_consolidated@1` est écrit dans l'outbox dans la même transaction que le dossier et l'audit.

## 4. État du dossier après consolidation

Le dossier est mis à jour en version DRAFT. Il n'est ni validé, ni délibéré, ni publié par cette opération. La validation reste une étape distincte ; la délibération doit être produite à partir de la version exacte du dossier validé. Un dossier déjà VALIDATED est refusé et doit passer par un workflow de correction/versionnement explicite.

## 5. Tests

- Moyenne pondérée et normalisation d'échelle.
- Coefficient de branche figé au moment de la saisie.
- Reconciliation après ajout d'une évaluation publiée.
- Appel répété idempotent.
- Rollback de classe complet si un élève n'a pas de dossier.
- Refus d'écraser un résultat manuel.
- Isolation tenant via les clés tenant-scoped et FK.
- Audit append-only et décodage de l'événement d'outbox.
- Accès HTTP réservé à ADMIN/DIRECTION.
- Tests de migration 078/079, workflow d'évaluation, agrégation, API d'évaluation et dossier académique.

## 6. Limites et prochaines étapes

- L'interface frontend de consolidation n'est pas encore construite.
- La consolidation couvre une matière et une période par opération ; le regroupement de plusieurs matières/périodes vers le semestre n'est pas encore livré.
- Les profils de bulletin congolais doivent encore distinguer les travaux journaliers, examens, totaux/maxima semestriels, deux semestres et quatre périodes.
- ABSENT, EXEMPT, NON_RENDU et DISPENSE ont besoin de règles formelles avant d'entrer dans les calculs.
- Les examens de repêchage, les rangs, la conduite, l'application et les décisions de promotion/redoublement doivent rester dans le moteur de délibération versionné.
- Les coefficients utilisés par les anciennes notes sans snapshot sont résolus par fallback sur la configuration active ; un outil d'audit/migration de ces historiques est requis.
- Aucun PDF officiel n'est généré par ce lot. Le bulletin individuel doit rester un snapshot immuable lié à une délibération validée, conformément au modèle de référence RDC déjà retenu.
- Une importation de l'application ASGI pendant la collecte des tests a créé l'instance globale `app` alors que `EDUNOVA_DATABASE_PATH` pointait vers `edunova.db`. Les métadonnées de cette base ont changé pendant cette fenêtre ; l'instance a pu initialiser le schéma et appliquer des migrations. Son contenu interne n'a pas été inspecté : la base doit être considérée comme potentiellement migrée et non vérifiée. Aucun rollback, restauration ou nouvelle ouverture n'a été tenté. Le `tests/conftest.py` force désormais `EDUNOVA_DATABASE_PATH=:memory:` avant tout import de l'application ; un test de vérification post-correction n'a pas modifié les métadonnées de la base. Aucun commit, push ou déploiement n'a été effectué.
