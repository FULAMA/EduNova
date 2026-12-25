# Règles de maturité et de preuve

## Règles publiées à auditer, sans les changer silencieusement

La grille GTSE source définit : 0 non conçu; 1 conçu/documenté; 2 implémenté; 3 testé reproductiblement; 4 validé métier signé; 5 exploité en conditions réelles mesurées. Elle précise : documentation seule au plus niveau 1; sans preuve de production au plus niveau 3; élément non prouvé = NOT_SCORED. La mission propose de préciser certains niveaux, mais ce sont des options soumises à ratification.

| Niveau | Source existante | Clarification proposée (non ratifiée) | Preuve minimale |
|---:|---|---|---|
| 0 | non conçu | capacité explicitement hors périmètre ou absente | inventaire versionné et recherche délimitée |
| 1 | conçu/documenté | conception ou spécification seulement | document approuvé, aucune preuve runtime |
| 2 | implémenté | code/contrat implémenté partiellement ou complètement mais non éprouvé par test reproductible | commit/build + chemin/fonction + inspection; statique seule ne montre pas que le comportement marche |
| 3 | testé reproductiblement | test technique reproductible (unitaire/intégration/API) avec oracle | run ID, build, env jetable, données/seed, commande, résultat/assertions |
| 4 | validé métier signé | parcours métier représentatif réalisé par rôles réels/simulés représentatifs, résultat signé | procès-verbal UAT, scénarios, déviations, valideurs |
| 5 | exploité en conditions réelles mesurées | usage réel en production mesuré, robustesse et exploitation documentées | période, cohortes/tenants autorisés, adoption, erreurs/incidents, SLO/restore, reviewers |

## Échelle de preuve, distincte du niveau de capacité

1. **Documentaire** : intention, règle, ADR. Elle ne prouve pas réalisation.
2. **Statique code** : fonction/route/UI/schema présents. Prouve une implémentation repérée, pas runtime.
3. **Test technique** : unit/integration/API avec résultat enregistré. Ne prouve pas navigateur/UAT/production.
4. **E2E navigateur** : parcours browser automatisé ou observé avec build/env/dataset. Ne prouve pas acceptation métier à lui seul.
5. **UAT métier** : acteurs et résultat représentatifs avec signoff.
6. **Conditions réelles** : usage mesuré et gouverné, période/volume/risques consignés.

## Plafonds recommandés à faire ratifier

- Documentation seule : maximum 1.
- Statique code sans résultat test : maximum 2.
- Tests techniques sans UAT : maximum 3.
- UAT signée sans données d'exploitation mesurées : maximum 4.
- Niveau 5 uniquement avec preuve réelle mesurée et robustesse; une démonstration n'y suffit pas.
- Si aucune preuve n'est disponible : NOT_SCORED, ne pas convertir automatiquement en 0.

Les plafonds sont candidats, car le texte original n'explicite pas le statut du code statique ni comment traiter E2E sans UAT. Les anomalies bloquantes (fuite tenant, double paiement, perte de dossier, restore invalide, règle légale non sourcée) restent capables d'imposer FAIL indépendamment du total.

## Règle d'attribution

Attribuer à une preuve principale un seul domaine/capacité et un seul scénario. Une même trace peut être citée en contexte dans d'autres dimensions, mais ne doit pas ajouter deux fois les mêmes points. Documenter les dépendances et le motif du niveau choisi.
