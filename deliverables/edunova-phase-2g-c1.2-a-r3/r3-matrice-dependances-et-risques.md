# C1.2-A-R3 — Dépendances, risques et ordre de levée

## Graphe de dépendances

```text
B-02 ─┬─> B-01 ─> B-10 ─> B-11 ─┐
B-09 ─┤          │               │
B-03 ─> B-04 ─> B-05 ─> B-16 ───┼─> B-14 (atomicité démontrée)
B-12 ─> B-13 ────────────────────┤
B-06 ─> B-07 ─> B-08 ─> B-09 ──┤
B-06 ─> B-15 ────────────────────┘
```

Le diagramme identifie des dépendances de validation; il n'autorise pas le développement parallèle d'un système de purge, d'API ou de stockage.

## Risques prioritaires

| Risque | Impact | Déclencheur / preuve manquante | Barrière proposée |
|---|---|---|---|
| Faux ACK après conflit/no-op | Historique scolaire inexact | Receipt de revue confondu avec commit batch | Types distincts, test d'invariant; B-07/08/14 |
| Double écriture ou statut divisé | Présences partielles, batch non clos | Crash/race entre write, receipt, review, outbox | Transaction logique prouvée sur les deux DB; B-14 |
| Ancien compte/tenant exposé | Données élèves cross-tenant | Partition IDB actuelle user-only et clé dans même DB (code observé) | Blocage lock/owner + chiffrement adapté et tests navigateur; B-12/13 |
| Rejeu après compaction/rotation | Collision, perte de clé non-réutilisable ou fuite | HMAC alias/clé non migrés | Version/domain separation et migration prouvée; B-03/04 |
| Mauvaise affectation historique | Pointage attribué à mauvaise classe | Roster courant utilisé comme preuve | Intervalles approuvés et revue ambiguïté; B-06/15 |
| Autorité trop large/auto-approbation | Fraude ou audit non fiable | Permission rôle seule ou délégation floue | Matrice scoping/signature et tests; B-02/08/09 |
| Rétention illégale ou perte de preuve | Atteinte aux droits ou dossier incomplet | 30 jours/36 mois repris sans juriste | Blocage purge jusqu'à avis; B-05/16 |
| Retry abusif / budget contourné | DoS ou délai de saisie | Comptage client/non atomique | Compteurs serveur atomiques + Retry-After non raccourci; B-10/11 |

## Séquence de levée

1. Établissements remplissent D1; juriste RDC complète D2. Aucune valeur candidate n'est silencieusement activée.
2. CTO ratifie les paramètres techniquement ratifiables et nomme l'owner de clés.
3. Architecture spécifie transaction/co-localisation et plan d'essais DB jetables, sans base persistante.
4. Preuves crypto, appareil, autorisation et affectation sont recueillies.
5. Tests d'abord unitaires et contractuels, puis intégration/API/DB, enfin vrais E2E navigateur/appareils; labels distincts, artefacts conservés.
6. Revue CTO spécifique décide ou bloque C1.2-B. R3 ne déclenche pas cette phase.

Tous les risques restent ouverts jusqu'à pièces reproductibles et autorités signataires compétentes.
