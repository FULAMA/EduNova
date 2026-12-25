# Validateur R1.2 — conception, résultats et limites

## Portée et référence

`validate_grid_r12.py` est un contrôleur documentaire autonome de la photographie GTSE-1500 R1/R1.1, pas un évaluateur générique ni un test de l’application. Il lit les sources historiques sans les modifier. Les faits figés du snapshot (20 dimensions, somme historique 105, B Finance 8→3, complément 23/18/77 et valeurs documentées) sont commentés dans le code et contrôlés en plus d’un recalcul à partir des tableaux. Ces attentes en dur détectent une dérive de ce snapshot; elles devront être versionnées si un nouveau référentiel est ratifié.

## Contrôles implémentés

- Présence des documents R1/R1.1 attendus, de la grille et du complément.
- Table Markdown repérée par colonnes; séparateur requis; pipes échappés reconnus; nombre de cellules contrôlé; tables identiques dupliquées refusées.
- IDs 1–20, noms et IDs uniques, 20 dimensions exactes, poids entiers positifs.
- A : calcul Decimal au centième, somme 100,00, Hamilton (restes puis ID ascendant), comparaison de chaque valeur au tableau.
- B : identité source de chaque ligne, somme 100, un seul poids changé, et Finance 8→3.
- C : identité des dimensions, somme 100 et comparaison aux vingt valeurs du vecteur R1.1.
- Complément : somme des cinq lignes touchées, ligne Autres 15, total publié, reste recalculé `105 − 23 = 82`, total additif reconstitué et avertissements non additifs.
- Erratum R1.2 présent et confirmant explicitement IA reste 4 et Finance 8→7.
- Diagnostic explicite et code retour non nul pour erreur; code 0 pour contrôles réussis avec anomalies historiques signalées en WARN.

## Exécution de référence

Commande :

```powershell
python deliverables/edunova-gtse-1500-grid-correction-r1.2/validate_grid_r12.py
```

Résultat observé : exit `0`, `PASS` pour les contrôles structurels et arithmétiques, avec six avertissements historiques : grille source annonce 100, calcul = 105; « Autres 15 » publie 77 au lieu du reste 82; l’addition des lignes corrigées et de l’indicateur donne 105, pas 100; le pied complémentaire affiche 100/100 alors que le recalcul brut/additif est 105/105; l’indicateur est non additif; R1/03 dit IA 4→3 alors que le tableau donne 4. Ces avertissements ne sont pas des erreurs nouvelles et ne modifient aucun historique.

## Tests documentaires adversariaux

Commande :

```powershell
python -m unittest discover -s deliverables/edunova-gtse-1500-grid-correction-r1.2 -p 'test_validate_grid_r12.py' -v
```

Résultat observé : **13 tests, OK**. Le premier contrôle une copie intacte (exit 0 + WARN connus); les douze cas demandés modifient uniquement une copie temporaire et sont tous rejetés par un exit non nul : dimension supprimée; doublon; poids négatif; poids nul; somme inattendue; colonne manquante; séparateur malformed; nom modifié; valeur B différente; fichier source absent; ligne supplémentaire; valeur A arrondie ne satisfaisant plus le total/formule. Les sources dans le dépôt sont seulement copiées puis jamais écrites par le banc de test.

## Limites résiduelles

- Un script spécialisé ne prouve pas la vérité métier d’un poids ni l’absence de double comptage sémantique.
- Le scénario C est comparé au vecteur explicité par la revue R1.1, qui reste une transcription des mêmes données historiques, pas une autorité externe.
- Un changement simultané coordonné dans toutes les sources et références pourrait rester cohérent; il faut alors une nouvelle version/empreinte approuvée.
- L’analyse de tables est robuste pour ces formats, mais n’est pas un parseur complet de toute la syntaxe Markdown (HTML, tables imbriquées, pipe non standard, tableaux fragmentés).
- Une table présente avec une structure très inhabituelle peut être signalée comme absente plutôt que réparée automatiquement; c’est volontaire, aucune correction silencieuse.
- WARN signifie contradiction historique attendue, pas validation d’un score officiel. PASS signifie seulement que les contrôles documentaires codés ont réussi.
- Aucune dépendance n’est ajoutée; bibliothèque standard Python uniquement. Aucun test applicatif n’est lancé.
