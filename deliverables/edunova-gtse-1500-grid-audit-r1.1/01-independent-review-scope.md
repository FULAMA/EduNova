# GTSE-1500 R1.1 — périmètre de revue indépendante

Date : 2026-12-25. Workspace : E:\EduNova-adr-implementation.

## Intention et indépendance

Revue distincte du travail de R1. Le dossier R1 est traité comme objet audité, pas comme autorité : recalcul manuel indépendant à partir de la grille GTSE historique et revue de code du validateur. Aucun scénario n'est ratifié.

## Contrôles d'intégrité

Branche attendue : codex/adr-002-003-004-implementation. HEAD initial contrôlé : 3dd93962fd8fa830aaffacbcafd821f27ea50c79, conforme au commit R1 attendu. Le dossier R1 contient 12 fichiers : 11 Markdown et validate_grid.py. Le dossier de sortie R1.1 était absent. L'état initial comporte dix chemins locaux non suivis préexistants; voir 12-final-integrity-report.md.

## Méthode

- Lecture intégrale des 12 fichiers R1, y compris validate_grid.py.
- Comparaison avec grille GTSE d'origine, grille complémentaire, livrables GTSE d'acceptation/verdict, audit de personnalisation et consolidation précédents.
- Recalcul indépendant des 20 poids, des trois scénarios et des sous-totaux avec arithmétique explicite.
- Revue statique du code du validateur; aucun nouveau run de ce script n'est nécessaire pour constater ses limites de contrôle. L'output R1 est considéré comme un résultat historique déclaratif et non comme notre exécution.
- Aucun test applicatif, service, navigateur, base ou migration utilisé.

## Limites

Cette mission ne valide ni la pertinence commerciale d'une pondération, ni la qualité réelle de l'ERP, ni l'exactitude d'une future note. Les sources établissent seulement les critères écrits, pas les avis des écoles, une validation UAT ou une ratification du propriétaire produit.

## Échelle de statut des constats

- **Confirmé** : calcul ou texte directement reproduit dans un fichier source lu.
- **Partiellement confirmé** : une partie est démontrée, mais la portée générale ou l'exhaustivité ne l'est pas.
- **Non vérifié** : dépend d'une décision humaine, d'une exécution applicative, d'un UAT ou de données non disponibles.
