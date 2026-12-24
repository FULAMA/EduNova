# EduNova — Phase 2D : pédagogie

**Périmètre traité :** évaluation, notes, consolidation, validation, bulletin, corrections et accès élève/parent.

## Travail réalisé

Le snapshot d’un nouveau bulletin inclut maintenant les informations tenant-scopées réellement disponibles : établissement, identifiant de l’établissement, identité et matricule de l’élève, année/période et matière lisible. La classe n’est ajoutée que si les inscriptions datées de la période indiquent une classe unique. Si plusieurs inscriptions recouvrent la période, le bulletin indique « À CONFIRMER » au lieu d’inventer une classe. Le rendu du bulletin utilise le logo encodé du profil lorsqu’il est disponible localement; aucun chargement distant de logo n’est fait pendant la génération.

La correction crée une nouvelle version du bulletin à partir d’un snapshot actualisé. Le bulletin précédent reste conservé. La publication continue d’exiger une délibération validée et un dossier académique validé dont les versions correspondent.

## Fichiers touchés

- `src/academic/application/dto/report_card_snapshot_context.py`
- `src/academic/application/interfaces/report_card_snapshot_context_provider.py`
- `src/infrastructure/repositories/sqlite_report_card_snapshot_context_provider.py`
- `src/academic/application/use_cases/prepare_report_card.py`
- `src/presentation/api/container.py`
- `src/infrastructure/rendering/pdf_report_card_renderer.py`
- `tests/integration/test_report_cards_http.py`

Pas de migration. L’extension du snapshot est versionnée par son hachage; l’historique des bulletins antérieurs n’est pas recalculé.

## Contrôles observés

- Création d’évaluation limitée à une période active correspondant à l’année et à la date, et à une affectation enseignant/classe/matière valide.
- Le calcul pondéré est centralisé dans `aggregate_assessment_scores`; les notes manquantes abaissent la couverture et ne deviennent pas silencieusement zéro.
- La consolidation lit les évaluations publiées et protège les dossiers déjà saisis manuellement ou validés.
- La soumission, publication, clôture et correction utilisent des états/version; après publication, la correction est réservée à ADMIN/DIRECTION et requiert une justification.
- Un dossier académique validé bloque la correction de note tant qu’une révision/reconsolidation n’est pas faite.
- Le bulletin est accessible au compte élève associé et au parent associé; les routes parent revérifient le lien parent/enfant.

## Limites restantes

1. Le dossier académique consolidé contient les moyennes et résultats par matière, mais pas les notes détaillées par période/examen attendues dans certaines formes de bulletin. Le PDF laisse ces cases vides et affiche l’information disponible sans reconstruire de fausses notes.
2. Le modèle school profile actuel ne fournit pas toutes les mentions administratives utilisées par le modèle PDF (province éducationnelle, commune, code officiel). Elles restent vides tant que l’établissement ne les renseigne pas par une donnée existante.
3. Un changement de classe pendant une période peut faire recouvrir deux inscriptions; le snapshot marque alors la classe « À CONFIRMER ». La règle de rattachement des notes de part et d’autre du transfert doit être validée avant automatisation.
4. Le comportement d’une correction de présence/note après clôture de l’année n’est pas uniforme; l’exception d’audit/réouverture doit être décidée, pas déduite.
5. Si aucune politique de notation n’est configurée, les valeurs legacy restent visibles dans le snapshot de politique; elles ne sont pas supprimées dans cette phase afin de préserver les établissements qui les utilisent.

## Tests

Lot ciblé : `test_report_cards_http.py`, `test_report_card_repository.py`, `test_pdf_report_card_renderer.py`, `test_assessments_http.py`, `test_assessment_gradebook_consolidation.py`, `test_sqlite_assessment_workflow.py` — **26 réussis**.

Le test HTTP vérifie le nom d’école, l’ID tenant, l’identité/matricule, la classe unique, l’année et le nom de matière présents dans le snapshot publié. Les autres tests couvrent les transitions, versions, corrections, cohérence de consolidation et rendu historique sans fabrication de valeurs. Le contrôle Ruff ciblé n’a signalé aucune erreur.

## Statut

**PHASE 2D — PARTIELLEMENT TERMINÉE : identité du bulletin fiabilisée; détail pédagogique et règles de transfert/clôture à compléter**  
**MIGRATION : AUCUNE**  
**BASES UTILISATEUR : INTACTES**  
**COMMIT / PUSH : AUCUN**
