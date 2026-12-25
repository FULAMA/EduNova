# Scénario B — calcul indépendant

## Total et minimalité

Les 19 poids inchangés totalisent 97. Finance passe de 8 à 3, soit −5; 97 + 3 = **100**. Les poids restent entiers et strictement positifs.

Au critère formulé par R1 (« minimiser le nombre de lignes modifiées »), une ligne est le minimum théorique, puisque 0 ligne laisserait le total 105. Une seule ligne peut enlever 5 tout en restant positive. Donc la minimalité arithmétique à une ligne est correcte.

## Impact relatif

Finance perd 5/8 = **62,5 %** de son poids. Son poids devient égal au poids Mobile (3) et inférieur à l'ensemble des dimensions à 4–7. Ce changement ne réduit pas uniformément toutes les dimensions et n'est pas une correction proportionnelle; il reflète une préférence forte pour réduire l'importance de la finance.

## Exemple équilibré de R1

Baisses : Finance −1, Gestion académique −1, Admissions −1, Sécurité −1, Intégrité −1. Cinq poids modifiés de −1 chacun; les 15 autres inchangés. Total :105−5=**100**. Valeurs minimales observées : Finance 7, Admissions 5, autres toujours positives. Exemple correct, mais les priorités relatives évoluent.

## Verdict du scénario B

Arithmétiquement exact et minimal au sens strict du nombre de cellules modifiées. Méthodologiquement, il ne peut pas être qualifié de « meilleure » correction sans arbitrage, car il retire une part majeure de l'importance financière. La somme seule ne tranche pas la politique produit.

Constat R11-F03 : le validateur R1 n'assure ni cette minimalité ni que seule Finance change. Il peut afficher un PASS si vingt autres noms distincts positifs totalisent 100, même si plusieurs lignes ne sont pas les dimensions source. Gravité élevée pour la confiance accordée au message PASS; statut confirmé. La table de R1 a toutefois été recalculée manuellement et est correcte.
