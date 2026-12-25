# Grille complémentaire — personnalisation guidée

La grille GTSE-1500 originale reste intacte. Elle totalise 100 points. Cette proposition de complément redistribue 5 points et conserve le total à 100; elle ne constitue ni une note de produit ni une modification de la grille source.

| Dimension touchée | Poids original | Nouveau poids | Variation |
|---|---:|---:|---:|
| Vision/positionnement | 3 | 2 | -1 |
| Couverture fonctionnelle | 6 | 5 | -1 |
| UX/UI | 6 | 5 | -1 |
| Architecture | 5 | 4 | -1 |
| Reporting | 3 | 2 | -1 |
| Personnalisation guidée et autonomie des établissements | 0 | 5 | +5 |
| Autres 15 dimensions | 77 | 77 | 0 |
| **Total** | **100** | **100** | **0** |

## Dimension proposée (poids 5)

Justification : l'autonomie tenant est une promesse produit explicite EDN-ARCH-001, transversale à l'usage, la sécurité et la maintenabilité. Cinq points donnent une visibilité autonome sans surpondérer une plateforme de configuration avant preuve métier.

Niveaux : 0 = aucune capacité configurée; 1 = documentation seulement; 2 = fonctionnalités isolées implémentées (par exemple politique académique, branding ou module annexe); 3 = capacités vérifiées par tests reproductibles et permissions, versions et effets historiques vérifiés; 4 = recette signée par plusieurs profils d'école, flux de publication/rollback/compatibilité validés; 5 = usage réel mesuré sur au moins deux établissements indépendants et deux cycles de version, avec taux de réussite/erreur, adoption et incidents documentés.

Preuves objectives : run ID, commit/build, environnement/dataset non sensible, versions de config, résultat avant/après, logs/audit, tests positifs/négatifs inter-tenant, rollback, compatibilité release, observations tâche chronométrées, date et reviewer.

Validateurs : product owner, responsables scolaires académiques/finance/RH, sécurité, QA/ops et délégué privacy/legal pour règles locales.

Bloquants indépendants du score : fuite inter-tenant; contournement d'une permission; mutation historique d'un bulletin/reçu; double effet financier; script/expression arbitraire; configuration incompatible publiée sans barrière; impossibilité de récupérer ou exporter les données tenant.

## Évaluation de ce dossier

Non notée. L'inspection statique rend visibles des composants mais aucune session réelle, test, UAT ou utilisation mesurée n'a eu lieu. Documentation seule plafonne au niveau 1 selon la grille originale; les fichiers source montrent des implémentations, mais sans exécution on ne donne aucun niveau global.
