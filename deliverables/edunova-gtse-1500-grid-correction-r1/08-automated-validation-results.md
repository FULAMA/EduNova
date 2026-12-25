# Résultats du contrôle documentaire automatique

Le script local validate_grid.py est un validateur documentaire autonome en Python standard library. Il ne charge ni le code applicatif, ni base, ni réseau, ne change aucun fichier et ne requiert aucune installation. Il lit seulement :

- deliverables/edunova-gtse-1500/gtse-1500-grille-notation-produit-20-dimensions.md;
- deliverables/edunova-gtse-1500-customization-audit/11-grille-notation-complementaire.md;
- les scénarios A/B/C et la table complémentaire du présent dossier.

## Exécution de référence

Commande exécutée : python deliverables/edunova-gtse-1500-grid-correction-r1/validate_grid.py

Sortie obtenue :

    SOURCE: count=20 sum=105
    SOURCE: anomaly detected as expected (published total is 105, not 100).
    SCENARIO A: PASS (20 unique; formula; decimal 100.00; integer Hamilton 100).
    SCENARIO B: PASS (20 unique positive integer weights; total=100).
    SCENARIO C: PASS (20 unique positive integer weights; total=100).
    PUBLISHED COMPLEMENT: listed source=100, listed new=100, 'other 15'=77, source-derived other 15=82.
    PUBLISHED COMPLEMENT: inconsistency detected as expected; not accepted as an additive grid.
    NEW COMPLEMENT: PASS (explicit non-additive indicator and double-counting discussion).
    OVERALL: PASS for corrected candidates; historical 105-point source and old complement are flagged, not silently repaired.

La ligne OVERALL passe les invariants des **candidats nouveaux** tout en maintenant les anomalies historiques comme écarts documentés. Elle ne signifie pas que la grille a été approuvée ni que l'ancien total 100 est valide.

## Couverture et limites

Le script contrôle 20 lignes, IDs/noms uniques, poids positifs, sommes, formule 100/105, arrondi au centième, méthode des plus grands restes, sous-total historique « autres 15 » et caractère non additif de l'indicateur proposé. Il n'évalue pas le bien-fondé métier des poids, l'absence de chevauchement sémantique exhaustive, les preuves applicatives ou un score d'établissement. Le contrôle n'est pas un test applicatif.
