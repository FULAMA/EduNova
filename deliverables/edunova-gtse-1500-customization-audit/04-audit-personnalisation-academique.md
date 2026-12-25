# Audit de personnalisation académique

## Capacités relevées

- Années, périodes, calendriers, structures, niveaux/classes, options, matières et affectations ont des entités, routes et écrans dédiés. Exemples : routes/academic_years.py, academic_structures.py, academic_calendars.py, academic_catalogues.py; frontend/src/features/setup/AcademicSetupPage.tsx et AcademicStructureSection.tsx.
- AcademicPolicyProfile permet mode numérique, compétences ou hybride, échelle, seuils, précision, niveaux de compétence, portée école/niveau/année et dates d'effet.
- Migration 058 fournit version par tenant et portée, statut DRAFT/ACTIVE/ARCHIVED, unicité d'une politique active par portée et immutabilité de champs après activation. ManageAcademicPolicies refuse la modification d'une version non brouillon et impose une nouvelle politique pour changer de portée.
- AcademicPolicySection.tsx permet créer, éditer les brouillons, activer et archiver. API academic_policies.py distingue ADMIN pour mutation et ADMIN/DIRECTION pour lecture.
- Les bulletins ont version, snapshot et hash exposés par report_cards.py; préparation, publication et correction sont des opérations distinctes.

## Manques et limites

1. Pas de preview d'un nouveau barème sur un jeu connu avec comparaison avant/après, explication des élèves impactés et confirmation métier.
2. Pas de circuit d'approbation indépendant démontré entre auteur, reviewer et activateur de politique.
3. Une politique archivée ne peut pas être réactivée selon migration 058. La restauration doit créer une nouvelle version explicitement dérivée et ne jamais écraser l'historique.
4. Une version de politique existe, mais les preuves consultées ne montrent pas que chaque résultat, délibération et bulletin référence la version de politique exacte ayant servi au calcul pour toutes les branches.
5. Les modèles d'impression et critères de promotion restent des opérations de domaine; ne pas les laisser modifier via un builder sans contrats métier.

## Niveau réel

PARTIAL / NOT_TESTED. Les structures et politiques sont implémentées à des degrés différents; la campagne de ce dossier n'a pas été exécutée. Les scénarios de tests existent dans tests/integration/test_academic_policies_http.py et tests/integration/test_academic_record_http_sqlite.py, mais leurs résultats n'ont pas été vérifiés ici.

## Priorités recommandées

P0 : relation durable entre calcul et policy version; preview pure et signée; test d'absence de réécriture historique. P1 : historique lisible, comparaison versions, workflow de validation et restauration par nouvelle version. P2 : simplifier l'assistant d'année, périodes et structures sans fusionner les bounded contexts.

Critère d'acceptation : sur données synthétiques, la candidate montre les effets et écarts; l'activation lie nouveaux calculs à la version approuvée; bulletins publiés restent bit-à-bit inchangés; tenant voisin ne voit ni politique ni aperçu.
