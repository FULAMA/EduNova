# Gouvernance candidate de la grille GTSE-1500

**Aucune personne ni organisation n’est désignée comme autorité.** Les fonctions ci-dessous sont des rôles à pourvoir par décision institutionnelle.

## Rôles à désigner

- **Propriétaire de grille :** maintient définitions, correspondances et propositions; ne ratifie pas seul sans mandat explicite.
- **Autorité de ratification :** organe/personne habilité(e) par l’institution; approuve poids, version, date d’effet et portée.
- **Évaluateur métier :** apporte scénario et résultat de son domaine.
- **Évaluateur technique / QA / sécurité :** vérifie la méthode et les preuves relevant de son expertise.
- **Auditeur indépendant :** examine la cohérence et les preuves, sans s’auto-attribuer l’autorité de décision.
- **Secrétaire du registre :** conserve décisions, dissentiments, appels et versions.

## Cycle et états

1. Proposition versionnée, motivée et chiffrée → `PROPOSED`.
2. Revue métier, risque, mathématique et sensibilité → `UNDER_REVIEW`.
3. Décision explicite avec rôle habilité, date d’effet et signature → `APPROVED` ou `REJECTED`.
4. Une version remplacée après adoption passe à `SUPERSEDED`; son historique reste lisible et immuable.
5. **Adoption** signifie mise en application après date d’effet; **publication** signifie communiquer la version et son statut. Ni audit ni recommandation ne vaut approbation.

## Garde-fous

- Chaque changement de poids indique l’auteur, les points transférés, le rationnel métier, les effets sur scénarios/seuils et l’analyse de sensibilité. Somme = 100 si la version est un score sur 100.
- Les poids et définitions sont séparés des notes observées. Ne pas recalculer rétrospectivement sans décision et conserver les scores sous version d’origine.
- Deux notateurs indépendants; désaccord consigné, adjudication séparée; conflits d’intérêts déclarés; appel possible auprès d’un rôle non impliqué dans la notation initiale.
- Réévaluation périodique à cadence institutionnelle à définir, et événementielle après incident critique, changement de règle métier ou évolution de périmètre.
- Conserver références/empreintes des preuves, métadonnées et accès nécessaires; minimiser données personnelles, appliquer durée/permissions à ratifier.
- Publier version, statut, date d’effet, méthode, couverture `NOT_SCORED`, réserves et anomalies bloquantes. Ne pas publier un total officiel si la version n’est pas approuvée ou si son calcul est incomplet.

## Registre initial des décisions

| ID | Décision | Statut | Décideur autorisé | Échéance / effet |
|---|---|---|---|---|
| R12-D01 | Choix des poids A/B/C ou scénario alternatif | `UNDER_REVIEW` | À désigner | En attente |
| R12-D02 | Indicateur personnalisation non additif ou nouvelle grille additive | `PROPOSED` — recommandation non additive | À désigner | En attente |
| R12-D03 | Adoption du référentiel maturité 0–5 et portes bloquantes | `PROPOSED` | À désigner | En attente |
| R12-D04 | Rôles institutionnels, appels, conservation et cadence de revue | `PROPOSED` | À désigner | En attente |

Ce registre ne contient aucune approbation fictive et ne constitue pas une décision CTO ratifiée.
