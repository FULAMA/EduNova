# Revue de cohérence des 15 livrables publiés

Documents relus intégralement : 01-cadrage-et-perimetre.md à 15-decision-cto-et-verdict.md de deliverables/edunova-gtse-1500-customization-audit. Les constats ci-dessous concernent les documents, et non un défaut produit reproduit.

## Contradiction bloquante — pondération

gtse-1500-grille-notation-produit-20-dimensions.md énumère 20 poids :
3, 6, 7, 6, 8, 5, 6, 5, 6, 4, 5, 7, 7, 7, 5, 4, 3, 4, 3, 4.
Leur somme est **105**, tandis que l'introduction annonce 100.

11-grille-notation-complementaire.md affirme que les cinq dimensions retouchées (Vision, Couverture, UX/UI, Architecture, Reporting) totalisent 23 et que les 15 autres font 77. Or les cinq font bien 23, mais les autres font **82** (total original 105). Les modifications indiquées retirent seulement 5 points aux anciennes dimensions, puis ajoutent 5; le total réel demeure **105**, pas 100. Le 100 affiché dans le tableau n'est donc pas démontré.

Correction documentaire proposée dans le présent dossier : ne pas réécrire les historiques. Faire approuver une grille complémentaire distincte : réduire explicitement les 20 dimensions anciennes à 95 points, puis ajouter 5 points d'autonomie. Répartition candidate à ratifier :

| Dimension | Ancien poids publié | Poids normalisé proposé |
|---|---:|---:|
| Vision/positionnement | 3 | 3 |
| Couverture fonctionnelle | 6 | 5 |
| Gestion académique | 7 | 6 |
| Admissions/élèves | 6 | 5 |
| Finance | 8 | 7 |
| RH | 5 | 5 |
| UX/UI | 6 | 5 |
| Workflows | 5 | 5 |
| Permissions | 6 | 5 |
| Portails | 4 | 4 |
| Architecture | 5 | 5 |
| Multi-tenancy | 7 | 6 |
| Sécurité | 7 | 6 |
| Intégrité données | 7 | 6 |
| Fiabilité | 5 | 5 |
| Offline | 4 | 4 |
| Mobile | 3 | 3 |
| Interopérabilité | 4 | 4 |
| Reporting | 3 | 3 |
| IA | 4 | 3 |
| **Sous-total dimensions existantes** | **105** | **95** |
| Personnalisation guidée (nouvelle dimension) | — | 5 |
| **Total cible** | — | **100** |

Cette proposition réduit au total 10 points des anciennes dimensions et ajoute 5 points. Les niveaux et évaluations historiques doivent rester associés à la grille originale; le nouveau poids ne s'applique qu'après approbation et nouvelle version de grille. Aucune note de produit n'est recalculée dans cet audit.

## Cohérence de fond

| Sujet | Cohérent | Réserve à rendre explicite |
|---|---|---|
| Présence vs conception | Les docs répètent qu'une route/composant n'est pas une validation de production et que la mission n'a pas exécuté de tests. | Le rapport devrait toujours employer « implémenté statiquement, non testé ici » pour éviter que « réel » soit lu comme opérationnel. |
| Custom modules | Le dossier les décrit comme fiches annexes, pas champs natifs du cœur; migration 085 confirme JSON de définition tenant-scoped. | « sécurisée » ne peut pas être conclu sans contrôle d'accès sensible au champ et test d'isolement adversarial. |
| Académique | Version/DRAFT/ACTIVE/ARCHIVED, date d'effet et immutabilité sont étayés par migration 058 et code. | Le lien policy_version → chaque calcul/résultat/bulletin est explicitement incertain; ne pas promettre non-rétroactivité intégrale avant preuve. |
| Finance | Fee version et snapshots d'affectation sont étayés par les réponses et migrations. | Les rapports n'ont pas prouvé parcours complet publication/approbation/annulation, ni toutes les références de version en écritures. |
| Audit/rollback | Audit branding immuable et snapshots de documents existent. | Audit, historique et restauration ne sont pas un mécanisme transversal; l'archivage de policy n'est pas un rollback. |
| Constructeurs | Les listes de fonctionnalités non trouvées sont cadrées comme recherches ciblées. | Ce constat ne prouve pas leur absence de chaque sous-système non parcouru; conserver la qualification NOT_FOUND après recherche. |
| Priorités P0 | L'audit pointe plusieurs risques importants avant une autonomie plus grande. | Aucune corruption/faille n'a été exécutée ou démontrée. P0 signifie ici « gate avant exposition/publication à fort impact », jamais incident avéré. |
| Verdict | NOT ENOUGH EVIDENCE est compatible avec une inspection statique sans UAT/test. | Le score complémentaire ne peut être reporté ni calculé avant correction de l'arithmétique. |

## Dépendances insuffisamment explicites

Les docs mentionnent D1/D2, autorités scolaires, experts légaux, sécurité, QA et ops. Il faut avant implémentation : un propriétaire unique par bounded context; RACI auteur/reviewer/approbateur; versions de règles locales sourcées; décision sur classification des champs custom; compatibilité SQLite/PostgreSQL; stratégie de restoration; et autorisation distincte pour environnements et tests.

## Conclusion de revue

Les recommandations d'ensemble sont prudentes et cohérentes. Le défaut documentaire de la grille est certain et doit être corrigé dans toute communication/score futur. Les autres réserves sont des limites de preuve ou une formulation à clarifier, pas des défauts d'exécution démontrés.
