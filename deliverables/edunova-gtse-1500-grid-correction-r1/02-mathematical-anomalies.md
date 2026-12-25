# Anomalies mathématiques documentaires

## Anomalie 1 — somme principale erronée

Les poids publiés sont :
3 + 6 + 7 + 6 + 8 + 5 + 6 + 5 + 6 + 4 + 5 + 7 + 7 + 7 + 5 + 4 + 3 + 4 + 3 + 4 = **105**, non 100.

Le compte, les identifiants 1–20 et la positivité sont corrects. Les duplications de dimension ne sont pas détectées dans cette liste. L'erreur est la différence de total, pas une dimension manquante.

## Anomalie 2 — table complémentaire

La table de l'audit de personnalisation diminue de 1 Vision, Couverture, UX/UI, Architecture et Reporting; ajoute Personnalisation (+5); et affiche « autres 15 » inchangés à 77. Or les 15 dimensions non touchées ont pour poids source une somme de **82**. Les 5 lignes touchées totalisent 23. Les vraies valeurs sources donnent 23 + 82 = 105. Le tableau complémentaire source affiche donc un faux total de 100 et un faux sous-total de 77. Le total après ses modifications affichées serait encore 105 (18 + 82 + 5).

## Anomalie 3 — protocole de note

La formule source « points = poids × niveau/5 » est cohérente pour un barème dont les poids totalisent la borne annoncée. Elle ne corrige pas le total des poids. Sans précisions, le plafond documentaire « documentation seule max 1 » et « no production evidence max 3 » ne disent pas comment une preuve statique, un test technique, un E2E, un UAT partiel ou des données manquantes combinent leur plafond. Voir 06.

## Anomalie 4 — risque de double compte complémentaire

« Personnalisation guidée » recouvre des preuves déjà portées par Vision, Couverture, UX/UI, Workflows, Permissions, Architecture, Multi-tenancy, Sécurité, Intégrité, Fiabilité, Reporting et Interopérabilité. L'additionner aux 20 dimensions sans redistribution recompte les mêmes capacités. Le traiter comme indicateur transversal non additif est la seule lecture prudente tant que le propriétaire produit n'a pas ratifié une nouvelle grille primaire.

## Impact

Aucun score produit exploitable sur 100 ne doit être publié depuis les poids historiques. Les résultats déjà calculés avec niveaux doivent rester archivés avec leur version et leur ancienne convention; ne pas recalculer sans gouvernance et décision explicite.
