# Lot 4 — Fondations du cahier de notes enseignant

Date : 15 décembre 2026  
Branche : `dev/edunova-completion-2026-12-14`  
Base observée : `4c95abe`

## Livré

- Le portail enseignant affiche ses affectations actives (classe, matière, année scolaire).
- Une action permet de charger la liste des élèves actifs d'une classe et d'une année scolaire.
- Le nouvel endpoint `GET /teacher/assignments/{academic_class_id}/{academic_year_id}/students` est réservé aux rôles `PROF` et `TEACHER`.
- Le serveur vérifie l'affectation de l'utilisateur connecté avant de retourner le roster. L'identité de l'enseignant n'est jamais fournie par le client.
- Le roster est calculé en SQL à partir des affectations élèves `ACTIVE`, avec filtre tenant, classe, année scolaire et élève actif.
- La réponse ne contient que l'identifiant technique nécessaire à l'interface, le nom, le prénom et le matricule. Aucun email ni donnée personnelle non nécessaire n'est exposé.
- La récupération est bornée par classe/année et évite le chargement global des élèves du tenant.

## Validation

- Backend `test_teacher_assignment_http.py` : 10 tests passés.
- Backend ciblé `test_teacher_assignment_http.py` + `test_academic_record_http_sqlite.py` : 30 tests passés avant l'ajout du test de roster ; la suite teacher seule a ensuite été relancée avec 10 tests passés.
- Frontend : 49 fichiers, 237 tests passés.
- Oxlint sur les fichiers frontend modifiés : 0 warning, 0 erreur.
- Ruff sur les fichiers backend modifiés : 0 erreur.
- TypeScript `tsc --noEmit` : succès.
- Build Vite : succès, 804 modules transformés.
- `git diff --check` : succès.

## Limites assumées — ne pas confondre avec un cahier de notes terminé

Cette tranche livre la sélection d'affectation et le roster sécurisé. Elle ne livre pas encore la saisie des notes depuis l'interface.

Le modèle académique actuel stocke une moyenne par matière et par période, pas les évaluations individuelles (interrogations, devoirs, examens). En outre, la création d'un dossier académique exige aujourd'hui un `total_credits` et demeure réservée à ADMIN. Le portail ne doit donc pas inventer les crédits, créer des dossiers implicitement ou contourner les règles d'initialisation.

La prochaine tranche doit résoudre explicitement :

1. Accès enseignant aux périodes actives de ses années affectées.
2. Lecture du statut du dossier académique sans exposer les notes d'autres matières.
3. Initialisation contrôlée des dossiers (ou pré-initialisation par la Direction) avec calcul officiel des crédits depuis les coefficients de matières.
4. Saisie de la moyenne de la matière affectée, anti-doublon, version/concurrence, audit acteur.
5. État brouillon, confirmation et workflow de correction/validation par la Direction.
6. Tests d'isolation tenant, affectation révoquée, période hors année, matière non affectée, dossier absent, double soumission et conflit de version.

Aucune migration, modification de base de données existante, commit, push ou déploiement n'a été effectué dans cette tranche.
