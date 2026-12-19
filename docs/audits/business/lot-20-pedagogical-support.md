# Lot 20 — Suivi pédagogique individualisé et prévention

Date : 15 décembre 2026  
Migration : `069_student_support_interventions`

## Fonctionnalités livrées

- Le diagnostic de risque individuel existant exploite les résultats et signaux d'assiduité de la période scolaire.
- Le panneau de diagnostic peut transformer explicitement un plan de remédiation en plan de suivi.
- La direction choisit un enseignant responsable, le type d'intervention, l'objectif et la date de suivi.
- Le plan conserve les actions recommandées, le niveau/score de risque source et la période scolaire.
- Statuts contrôlés : PLANNED → IN_PROGRESS → COMPLETED ou CANCELLED.
- La clôture exige un bilan.
- L'enseignant ne consulte que les interventions qui lui sont affectées et ne peut modifier que celles-ci.
- ADMIN/DIRECTION disposent de la vue globale et d'une synthèse agrégée de charge et de suivis en retard.
- Les événements de création et de changement de statut sont append-only.

## Sécurité pédagogique

- La création d'un plan est une action humaine explicite ; un diagnostic IA ne crée jamais seul une intervention.
- Les niveaux de risque guident l'accompagnement et ne déclenchent aucune sanction, exclusion ou décision de délibération.
- Le gateway IA conserve le refus d'envoi des données individuelles par défaut.
- Les enseignants ne reçoivent pas une liste globale de tous les élèves à risque : ils voient leurs dossiers affectés.

## Limites

- Le score de risque actuel est une analyse par élève et période ; ce lot ne constitue pas encore un modèle longitudinal de décrochage multi-années.
- Pas de prédiction statistique calibrée sur des cohortes historiques ni de validation scientifique du score.
- Pas de messagerie parent/enseignant automatisée.
- Pas de données médicales ou diagnostics de santé à enregistrer dans les bilans.
- Les règles d'affectation enseignant-classe doivent être renforcées avant de permettre aux enseignants de créer eux-mêmes des plans pour des élèves non affectés.

## Validation

- Tests : création, isolation tenant, affectation à un membre actif, transitions de statut, bilan obligatoire, refus d'accès et synthèse par enseignant.
- Migration validée en mémoire et sur copie de validation uniquement.

