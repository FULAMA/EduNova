# Revue statique indépendante du validateur

## Portée

Revue du code de `deliverables/edunova-gtse-1500-grid-correction-r1/validate_grid.py` sans exécution. Il s’agit d’un examen statique, pas d’un nouveau résultat de test.

## Constats

| ID | Résultat | Preuve dans le code | Conséquence |
|---|---|---|---|
| VAL-01 | Confirmé | `ROOT = Path(__file__).resolve().parents[2]` | Résout correctement la racine dans l’emplacement attendu; le script dépend de cet emplacement. |
| VAL-02 | Confirmé | `cells()` sépare les cellules sur chaque caractère `|` | Un pipe échappé dans une cellule brise le découpage; l’analyse Markdown n’est pas générale. |
| VAL-03 | Confirmé | `parse_main()` vérifie le nombre, le nom unique, la positivité et le total 105 | Ne vérifie pas des identifiants source uniques ni la séquence exacte 1–20. |
| VAL-04 | Confirmé | Contrôles scénario A recalculent les décimales, entiers et Hamilton | Le contrôle arithmétique A est substantiel pour le format courant. Le départage est par index de ligne; il coïncide actuellement avec l’ID car la source est triée. |
| VAL-05 | Confirmé | `parse_scenario()` contrôle séparément B/C : 20 lignes, unicité interne, positivité et total 100 | Ne compare pas les ensembles d’IDs/noms à la source. Une grille de 20 dimensions différentes, totalisant 100, peut satisfaire ces contrôles. |
| VAL-06 | Confirmé | Pas d’assertion dédiée sur les valeurs de B | Ne prouve ni que seule Finance change, ni que les autres poids restent identiques, ni que le critère de minimalité annoncé est satisfait. |
| VAL-07 | Confirmé | Les pieds de tableau ne sont pas analysés | Un pied de tableau incohérent peut échapper aux contrôles portant sur les lignes de données. |
| VAL-08 | Confirmé | `parse_complementary()` utilise des totaux constants et vérifie des mots-clés | Valide ce snapshot précis et la présence de termes, mais ne détecte pas le sens ou un double comptage réel. |
| VAL-09 | Confirmé | Pas de gestion centralisée des erreurs de lecture/parsing | Un fichier manquant ou mal formé peut produire une trace d’exception au lieu d’un diagnostic actionnable. |

## Évaluation

Le validateur constitue un contrôle documentaire utile des sommes et de certaines formules. Son statut PASS ne couvre pas la fidélité dimensionnelle de B/C, la conformité du texte narratif, la qualité des preuves, ni les chevauchements sémantiques. Sa sortie doit rester qualifiée de « contrôles documentaires sélectionnés réussis » et non de validation générale de la grille.

## Recommandations

Pour une version ultérieure, ajouter des schémas attendus pour ID et libellé, comparer chaque scénario au référentiel, vérifier les invariants propres à B, analyser les pieds de tableau et produire des erreurs lisibles avec code de sortie stable. Ajouter des contrôles de contenu ciblés pour les écarts entre texte et données. Toute modification du script appartient à un lot autorisé séparé; aucune n’est faite ici.
