# Lot 22 — Conformité académique et bulletin EduNova

Date : 17 décembre 2026  
Branche : `dev/edunova-completion-2026-12-14`  
HEAD observé avant ce lot : `4c95abe`

## 1. Référentiel externe consulté

Sources institutionnelles consultées le 17/12/2026 :

- MINEDU-NC, structure et niveaux : https://edu-nc.gouv.cd/niveaux
- MINEDU-NC, programmes nationaux : https://edu-nc.gouv.cd/programmes-nationaux
- MINEDU-NC, calendrier scolaire 2025-2026 : https://edu-nc.gouv.cd/wp-content/uploads/2025/10/CALENDRIER-SCOLAIRE-2025-2026.pdf
- Loi-cadre n°14/004 du 11 février 2014, article 79 : https://mail.leganet.cd/Legislation/Droit%20Public/enseignement/Loi14.004.11.02.2004.htm

Le ministère décrit notamment :
- Préscolaire : trois années de maternelle.
- Éducation de base : six années du primaire et deux années du CTEB (7e et 8e).
- Humanités générales : quatre années.
- Humanités techniques : quatre années.
- Humanités professionnelles : trois années.
- Examens certificatifs : ENAFEP, TENASOSP et EXETAT selon le cycle/parcours.

Le calendrier scolaire officiel 2025-2026 indique 222 jours ouvrables pour le primaire, le secondaire et le technique, et 192 jours pour le maternel. Ces nombres sont des paramètres annuels du calendrier, pas des règles de calcul des notes.

Le ministère présente les programmes nationaux comme des référentiels organisés par niveau et domaine d’apprentissage, avec approche par situations et développement de compétences. Il faut distinguer ces orientations des règles de notation et de passage : un programme ou une orientation pédagogique ne suffit pas à déduire un seuil de réussite.

## 2. Comparaison avec le bulletin fourni

Le document fourni concerne la 1re année des Humanités, option Secrétariat & Administration, année scolaire 2024-2025. Il présente un modèle de relevé semestriel avec :
- quatre périodes de travaux journaliers (deux par semestre) ;
- examens semestriels ;
- totaux par semestre et total général ;
- maxima différenciés par groupe de branches ;
- examen de repêchage ;
- pourcentage, classement/effectif, application et conduite ;
- décision de passage ou de redoublement ;
- signatures et sceau de l'établissement.

Les maxima observés (80, 160, 240, 320, 400, 480, etc.) sont propres à la répartition des branches de ce modèle. Ils ne doivent pas être codés comme barème universel.

Le document comporte une mention explicite interdisant sa reproduction. EduNova doit donc produire un modèle original reprenant les besoins métier et la structure informationnelle, sans fac-similé, sceaux, logos institutionnels ni reproduction exacte du graphisme protégé.

## 3. État logiciel observé

Fondations déjà présentes dans le worktree :
- profils de structure scolaire tenant-scoped et versionnés (migrations 057 et suivantes) ;
- modèle de référence RDC 2026 copiable, modifiable en brouillon par établissement ;
- cycles, parcours et niveaux de progression séparés des classes concrètes ;
- politiques académiques versionnées, échelles, seuils et modes NUMERIC / COMPETENCY / HYBRID ;
- snapshots de politique attachés aux dossiers académiques et délibérations ;
- périodes académiques et calendriers ;
- dossiers académiques versionnés, délibération validée, bulletin snapshoté, publication et correction versionnée.

Écarts restant importants :
1. Les résultats consolidés actuels contiennent essentiellement une moyenne par matière et coefficient. Ils ne conservent pas encore toutes les cellules P1/P2/examen/T1/P3/P4/examen/T2 du bulletin de référence.
2. Les entités Assessment et Grade existent dans le domaine, mais il faut vérifier et livrer leur persistance, API, workflows de saisie et consolidation avant de prétendre gérer le cahier de notes complet.
3. Le snapshot de bulletin actuel n'embarque pas encore le dossier complet d'identité élève, les métadonnées de l'établissement, le nom lisible des matières, le classement et les signatures.
4. Les règles de passage doivent rester configurées et sourcées par profil/version ; aucun seuil du modèle fourni ne doit être extrapolé à tous les cycles.
5. Les modalités de maternelle et d'évaluation par compétences nécessitent un modèle distinct du bulletin numérique des humanités.

## 4. Implémentation réalisée dans ce lot

- Le renderer PDF de bulletin passe au modèle EduNova version 2.
- Mise en page A4 paysage avec en-tête, identité établissement/élève, tableau semestriel, totaux, repêchage, synthèse de délibération et zones de signatures.
- Le renderer accepte un snapshot détaillé sous forme `school`, `student`, `academic`, `branches`, `maxima`, et `deliberation`.
- Les snapshots historiques contenant seulement `subject_results` restent pris en charge avec une table de moyennes consolidées.
- Le renderer ne lit aucune base de données : il ne consomme que le snapshot publié.
- Les notes absentes ne sont jamais reconstituées ou inventées.
- Tests unitaires ajoutés pour le modèle détaillé, la compatibilité historique et le refus de rendu d'un bulletin non publié.

Fichiers :
- `src/infrastructure/rendering/pdf_report_card_renderer.py`
- `tests/unit/test_pdf_report_card_renderer.py`

Validation :
- 3 tests unitaires renderer réussis.
- Ruff réussi sur les deux fichiers.
- `git diff --check` réussi sur les deux fichiers.

## 5. Limites de cette livraison

Cette tranche ne prétend pas encore produire un bulletin complet avec toutes les vraies notes : le modèle détaillé n'est pas encore alimenté par le cahier de notes et les métadonnées d'identité ne sont pas encore intégrées au snapshot de préparation. Pour les anciens snapshots, le PDF affiche explicitement une moyenne consolidée, sans inventer les notes de période.

Le test d'intégration existant `test_report_card_is_published_only_after_validated_deliberation_and_is_student_scoped` échoue actuellement avant la consultation des bulletins, car son contexte tenant est refusé. Un second test de ce fichier passe. Il faut isoler et corriger le montage de test ou la régression d'authentification sans affaiblir la vérification membership/tenant.

## 6. Suite technique requise

1. Modèle d'évaluation complet : types, périodes, barèmes, poids, évaluations multiples, notes brutes et conversions.
2. Cahier de notes par enseignant, limité à ses affectations, avec validation direction et audit des corrections.
3. Consolidation déterministe des périodes/semestres et contrôle des maxima.
4. Snapshot complet : école, province éducationnelle, élève, classe, option, année, matières lisibles, notes détaillées, maxima, rang/effectif, appréciations, décision et signatures.
5. Règles de délibération par cycle/niveau/option, versionnées et validées par l'établissement.
6. Rendu final, prévisualisation, tests visuels A4 et export PDF imprimable.
7. UAT avec établissements pilotes et vérification des référentiels officiels applicables.

Aucun seuil national non vérifié n'est imposé par ce lot. Aucun logo ou sceau officiel n'est fabriqué. Aucune base persistante n'a été migrée.

## 7. Contrôles d'intégrité du bulletin — tranche complémentaire

Le renderer du bulletin valide désormais les snapshots détaillés avant de produire le PDF :
- exactement 11 valeurs de maxima lorsque la ligne des maxima est fournie ;
- valeurs numériques finies et non négatives ;
- notes et totaux qui ne dépassent pas leurs maxima configurés ;
- total semestriel égal à la somme des deux travaux journaliers et de l'examen lorsque les trois composantes sont présentes ;
- total annuel égal aux deux totaux semestriels lorsque ceux-ci sont disponibles ;
- total général égal à la somme des totaux annuels des branches lorsque toutes les branches fournissent leur total annuel.

Le rendu sélectionne également une police Unicode disponible (Arial sous Windows, DejaVu Sans sous Linux) pour préserver les accents, les caractères français et les tirets typographiques. Les lignes de métadonnées sans libellé sont laissées vides au lieu d'afficher un faux champ « : — ».

Les snapshots historiques non détaillés restent rendus dans le format de compatibilité ; aucune note manquante n'est reconstruite. Ces contrôles vérifient la cohérence du snapshot, ils ne remplacent pas le futur moteur de consolidation des évaluations.

Tests ajoutés :
- rejet d'un total semestriel incohérent ;
- rejet d'une note supérieure au maximum ;
- rejet d'un total général incohérent.

Validation de la tranche :
- 32 tests ciblés (bulletins, délibération, portail élève, invitations parent/élève) réussis ;
- Ruff réussi sur les trois fichiers Python modifiés ;
- git diff --check réussi sur les quatre fichiers du lot ;
- aperçu PDF synthétique généré et contrôlé : une page A4 paysage, accents et tirets Unicode conservés ;
- le test de publication utilise maintenant une inscription active réelle dans son jeu de données, sans affaiblir le contrôle d'accès du portail élève.

La mise en page reste un modèle original EduNova : le bulletin de référence contient une mention interdisant sa reproduction. Nous reprenons donc les champs et les usages métier, pas le fac-similé graphique, les logos ni les sceaux du document source.
