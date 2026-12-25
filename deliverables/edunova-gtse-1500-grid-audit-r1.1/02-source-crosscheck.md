# Contre-vérification des sources et anomalies

## Sources consultées

- Grille originale : deliverables/edunova-gtse-1500/gtse-1500-grille-notation-produit-20-dimensions.md.
- Critères de scénarios/acceptation et verdict : deliverables/edunova-gtse-1500/gtse-1500-matrice-acceptation-et-preuves.md et gtse-1500-verdict-et-plan-de-validation.md.
- Table complémentaire et niveaux d'autonomie : deliverables/edunova-gtse-1500-customization-audit/11-grille-notation-complementaire.md; décisions de cadrage : 15-decision-cto-et-verdict.md.
- Consolidation : deliverables/edunova-gtse-1500-customization-consolidation/02-documentary-consistency-review.md, 05-prioritized-backlog.md, 11-acceptance-criteria.md et 13-final-cto-verdict.md.
- Tous les 12 fichiers R1; recherche sur les niveaux/poids dans les dossiers GTSE/R1 précédents.

## Registre des constats

| ID | Gravité | Source et preuve | Conséquence | Recommandation | Statut |
|---|---|---|---|---|---|
| R11-F01 | Bloquant score | grille originale annonce poids total 100; addition indépendamment vérifiée =105 | tout score sur 100 à partir de cette base est faux ou non défini | ne publier aucun score avant nouvelle grille ratifiée | confirmé |
| R11-F02 | Modéré | R1/03 dit IA 4→3; son tableau Scenario A donne IA 4, source 4, et baisse Finance + quatre poids 7 | explication narrative contredit les données; peut influencer un arbitre | corriger le texte dans une version documentaire ultérieure, sans écraser R1 | confirmé |
| R11-F03 | Élevé | validate_grid.py::parse_choice puis contrôle B/C n'assure que nombre, IDs internes uniques, noms internes uniques, poids positifs et somme 100 | B/C peuvent substituer une dimension et encore afficher PASS; B peut modifier plusieurs poids sans détection | joindre les ensembles à la source; vérifier exactement Finance 8→3 et 19 poids identiques, ou comparer les transformations prévues | confirmé |
| R11-F04 | Modéré | parse_main vérifie 20 noms uniques et poids positifs, mais pas les IDs source distincts/égaux à 1..20; B/C non reliés à la liste source | tableau mal indexé ou dimension remplacée peut échapper au contrôle | valider les IDs source/stratégies et l'égalité des ensembles | confirmé |
| R11-F05 | Modéré | validate_grid.py exclut les lignes Total puis ne lit que les lignes de données | total affiché en pied de tableau peut être erroné sans que le script le voie | parser et comparer les lignes de sous-total et total, ou supprimer les sommes redondantes | confirmé |
| R11-F06 | Modéré | le script fixe sum historique 105, remainder77/82 et noms ciblés | outil dédié à ce commit, pas validateur générique; toute évolution légitime provoque fail ou faux verdict si parser évolue | versionner les attentes et expliquer explicitement le mode « audit de cet instantané » | confirmé |
| R11-F07 | Élevé méthodologique | grille source : niveau 4 « validé métier signé », mais « no production evidence max 3 » | possible conflit: UAT signée sans production plafonnée sous le niveau explicitement décrit | définir quel type de production est requis et distinguer UAT d'exploitation avant notation | confirmé |
| R11-F08 | Modéré | R1/06 propose statique max2, technique max3, UAT max4, usage réel max5 | clarifie mais reste une proposition; conditions de maturité et NOT_SCORED ne sont pas ratifiées | propriétaire produit doit approuver des ancrages et un protocole d'adjudication | partiellement confirmé |
| R11-F09 | Modéré | table complémentaire R1 identifie des recouvrements; indicateur 0–5 n'a pas de seuils opérationnels complets | deux évaluateurs peuvent noter différemment; risque de double comptage subsiste dans l'usage | publier des ancrages observables, indicateur hors-total et preuves atomiques | confirmé |
| R11-F10 | Modéré | R1/08 reporte le PASS de son script; celui-ci est dépendant des fichiers scénario qu'il vérifie et le contrôle sémantique se limite à quelques mots | PASS valide certaines arithmétiques, pas l'exhaustivité des affirmations du rapport | séparer données attendues/version, contrôles mathématiques et revue humaine; éviter d'appeler cela une validation globale | confirmé |
| R11-F11 | Faible | parseur split sur caractères pipe et utilise index fixes; fichiers absents/mal formés lèvent exception non contextualisée | erreurs de format donnent un traceback plutôt qu'un diagnostic lisible; pipe échappé casse colonnes | gérer existence/colonnes et produire code d'erreur ciblé | confirmé |
| R11-F12 | Élevé gouvernance | R1/10 reste vide et en attente, aucun propriétaire/date/signature | aucune grille candidate n'a d'autorité officielle | maintenir état PENDING; version et approbateurs explicites avant application | confirmé |

## Cross-check des affirmations

- 20 dimensions et 105 points : confirmé par addition indépendante (03).
- Complément : 23 points sur les cinq lignes visées et 82 sur les quinze autres; le tableau affiche 23+77 et ajoute 5. Incohérence confirmée.
- A décimal : chaque valeur correspond à poids×20/21 et somme arrondie =100,00. A entier : somme 100, Hamilton conforme.
- B et C : sommes vérifiées à 100 et tous les poids sont positifs. La preuve de conformité du schéma à 20 dimensions est manuelle pour cette revue; le validateur de R1 ne l'établit pas.
- R1/10 n'a coché aucune décision. C'est cohérent avec l'interdiction de ratifier.

Les anciens documents restent inchangés. Cette contre-vérification ne remplace pas la décision produit sur les poids.
