# Lacunes, risques et dépendances

| Priorité | Lacune/risque | Impact | Dépendance / propriétaire proposé | Condition de fermeture |
|---|---|---|---|---|
| P0 | Aucune preview d'impact avant barème/frais publiés | résultat ou dette inattendus | académique/finance + CTO | seed reproductible, comparaison, approbation |
| P0 | Audit/version/permission non uniformes pour tout changement custom | modification sensible indétectable | sécurité + chaque bounded context | matrice qui, quoi, quand, avant/après et recette |
| P0 | Champs libres dans modules annexes sans classification métier | collecte excessive de données sensibles/mineurs | product/privacy/école | catégories autorisées, avertissements, accès minimal |
| P0 | Absence de version de schéma custom et de compatibilité | données illisibles après release | plateforme/DB | version, migration dry-run, rollback par nouvelle version |
| P1 | Pas de builders workflow/dashboard/document/report/API | autonomie incomplète | product + domaines | cas d'usage priorisés et limites fonctionnelles |
| P1 | Pas d'export/import config | dépendance SaaS et restauration limitée | SaaS/ops/privacy | format stable sans PII + validation isolée |
| P1 | Pas de séparation uniforme auteur/reviewer/activateur | erreur ou abus privilégié | école + sécurité | RACI ratifiée et contrôles serveur |
| P1 | API présente mais pas de résultat de validation exécuté dans cette mission | comportement réel incertain | QA | tests ciblés sur environnements jetables autorisés |
| P2 | UX quotidienne et accessibilité non observées | personnalisation perçue complexe | product/recherche UX | sessions avec utilisateurs ordinaires et admins |
| P2 | Coûts et limites de modules/records non quantifiés | abus, lenteur ou surcharge | ops | mesure et limites par tenant |

## Anomalies critiques

Aucune faille exploitable n'a été reproduite, car aucun test dynamique n'a été permis. L'anomalie de conception la plus importante est l'écart entre EDN-ARCH-001 (configurations isolées, historisées, datées et sans rétroactivité) et la couverture inégale observable : custom_modules n'a pas de version/restore/audit de définition dans migration 085. Cela ne prouve pas une corruption actuelle; cela empêche d'affirmer la conformité complète.

## Dépendances de décision

- Règles académiques réelles et calendrier : autorité de chaque école, jamais des valeurs inventées par le SaaS.
- Paie, fiscalité, données de mineurs, conservation et export : experts locaux et validation juridique.
- Quelles fonctions sont configurables par tenant et quelles restent invariants : owner produit + CTO + responsables de domaines.
- SLO, quotas et environnements : ops après mesure, sans seuil fictif.
- Reviewer/approbateur, délégation et révocation : matrice D1/RACI signée.

## Ordre de priorité

1. Contrat et gouvernance des configurations à effet métier.
2. Version/snapshot et simulation read-only pour académique et finance.
3. Permissions et audit uniformes.
4. Compatibilité/migration/rollback de configuration.
5. Champs personnalisés guidés dans un domaine bien borné.
6. Constructeurs spécialisés seulement si la demande utilisateur est prouvée.
7. Fonctionnalités avancées multi-établissements après UAT; aucun fork local.
