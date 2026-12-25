# R1.2 — traçabilité des constats R1.1

## Référence et limite de mission

Cette matrice couvre les constats et décisions des 12 documents R1.1. Le texte de mission reçu s’interrompt dans la Phase F après « compatibilité des évol… »; les phases, livrables et critères de clôture qui suivaient ne sont donc pas vérifiables. La décision « go » autorise le travail à partir du texte disponible et du HEAD réel `e701fd61575b83880e5775f83108aa2f0874aacf`; elle ne vaut pas ratification institutionnelle.

| ID | Constat R1.1 | Preuve | Gravité | Correction attendue | Livrable R1.2 | Statut |
|---|---|---|---|---|---|---|
| R11-F01 | La grille source annonce 100 mais somme 105 | Source 20 dimensions et somme recalculée | Bloquant pour un score | Maintenir l’anomalie visible; ne publier aucun score officiel avant ratification d’une grille totalisant 100 | 01, 08, validateur | Correction de traitement; poids non ratifiés |
| R11-F02 | Le texte de A annonce IA 4→3, alors que le tableau donne 4 | R1/03, lignes IA et conséquence | Modéré | Corriger dans une note séparée; expliciter la normalisation décimale et Hamilton | 01-scenario-a-erratum | Corrigé dans R1.2 seulement |
| R11-F03 | Le validateur R1 ne prouve pas la fidélité de B/C ni la règle propre à B | Revue VAL-05/06 | Élevé | Contrôler les IDs/noms source, le nombre de changements B et les valeurs calculées | validate_grid_r12.py, 05 | Couvert; adversarial vérifié |
| R11-F04 | Les IDs source ne sont pas validés | Revue VAL-03/05 | Modéré | Imposer IDs uniques et séquence attendue, égalité inter-tables | Validateur | Couvert |
| R11-F05 | Les pieds de tableaux ne sont pas contrôlés | Revue VAL-07 | Modéré | Comparer les sous-totaux/total publié avec recalcul | Validateur | Couvert pour les pieds pertinents |
| R11-F06 | Attentes de l’ancien script codées en dur | Revue VAL-08 | Modéré | Limiter les constantes aux faits versionnés et les documenter; recalculer les scénarios depuis la source | Validateur, 05 | Amélioré; certaines références historiques restent explicites |
| R11-F07 | Niveau 4 et plafond 3 en conflit | Grille source et R1/06 | Élevé méthodologique | Distinguer plafond technique et UAT; ne pas imposer de plafond production au niveau 4 | 02-maturity-rubric | Clarification proposée, ratification requise |
| R11-F08 | Ancrages/protocole de maturité non ratifiés | R1/06, R1.1/08 | Modéré | Définir des seuils, preuves, refus et rétrogradation comparables | 02-maturity-rubric | Proposition détaillée, ratification requise |
| R11-F09 | Indicateur de personnalisation non suffisamment mesurable | R1/07 et R1.1/07 | Modéré | Définir sous-critères et niveaux; le garder non additif | 04-personalization-indicator | Proposition; ratification requise |
| R11-F10 | PASS du validateur R1 ne vaut pas validation générale | R1/08 et revue VAL-08 | Modéré | Séparer contrôles machine et conclusions humaines | 05, 08 | Couvert |
| R11-F11 | Parsing fragile et erreurs peu lisibles | Revue VAL-02/09 | Faible | Parsing pipe échappé, structure complète, diagnostics et code de sortie stable | Validateur, tests adversariaux | Couvert; limites résiduelles documentées |
| R11-F12 | Décision humaine laissée vide | R1/10, R1.1/11 | Élevé gouvernance | Garder toutes les options PROPOSED / UNDER_REVIEW, aucune adoption implicite | 03, 06 | En attente, volontairement |
| R11-A01 | Les totaux A/B/C sont arithmétiquement valides | Recalculs R1.1/03–05 | Positif | Recalcul indépendant | Validateur, tests | Confirmé |
| R11-A02 | La table complémentaire donne 77 au lieu de 82 pour les 15 autres dimensions | R1/07, R1.1/07 | Élevé | Exposer l’écart et séparer l’indicateur du score principal | 04, 05, 08 | Confirmé; source historique non modifiée |
| R11-G01 | Risque de double compte entre dimensions | R1.1/05, /07, /09 | Élevé | Carte de propriété des preuves et règle de non-additivité | 03, 04 | Proposition |
| R11-G02 | Risque qu’un score pondéré masque un défaut critique | R1.1/09, grille originale | Élevé | Portes bloquantes indépendantes du total | 02, 03 | Proposition |
| R11-G03 | Comparabilité historique, fraîcheur, recours et conflits d’intérêt non résolus | R1.1/08–11 | Modéré | Gouvernance versionnée et conservation d’historique | 03, 06 | Proposition; autorité à nommer par l’institution |

## Classement

- **Correction obligatoire avant score officiel :** F01, F02, F03–F07, F09–F11, A02.
- **Amélioration recommandée :** ancrages d’évidence, analyse de sensibilité, gestion de fraîcheur, double notation et recours.
- **Arbitrage humain :** poids A/B/C, statut additif éventuel, propriétaire, autorité, portes bloquantes, délais et seuils.
- **Hors périmètre de la partie lisible :** tout texte de mission après le fragment tronqué de la Phase F, et toute mesure de performance réelle du produit.
- **Non vérifiable :** validité institutionnelle ou juridique des rôles, signatures, seuils et décisions.
