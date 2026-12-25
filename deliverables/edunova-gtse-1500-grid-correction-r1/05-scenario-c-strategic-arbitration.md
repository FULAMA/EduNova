# Scénario C — arbitrage stratégique EduNova

Proposition illustrative non approuvée. Elle privilégie sécurité, isolation, intégrité, fiabilité, simplicité d'usage et fonctionnement local; les poids sont entiers positifs et totalisent 100.

| # | Dimension | Poids stratégique candidat | Justification |
|---:|---|---:|---|
| 1 | Vision/positionnement | 2 | Nécessaire pour rester aligné à la promesse, mais moins mesurable que l'exécution métier. |
| 2 | Couverture fonctionnelle | 5 | ERP utile seulement si les parcours courants sont complets; plafonnée pour ne pas compter deux fois chaque domaine. |
| 3 | Gestion académique | 7 | Cœur du cycle scolaire, des notes aux bulletins et promotions. |
| 4 | Admissions/élèves | 5 | Dossier source de vérité à préserver pendant tout le cycle. |
| 5 | Finance | 7 | Argent, reçus et soldes demandent intégrité et preuve; poids élevé. |
| 6 | RH | 4 | Gestion importante, mais règles locales de paie doivent rester conditionnées à validation. |
| 7 | UX/UI | 6 | L'usage simple est une promesse produit; réussite des tâches et accessibilité doivent être mesurées. |
| 8 | Workflows | 5 | État, approbation et reprise évitent les traitements ambigus; pondération équilibrée. |
| 9 | Permissions | 6 | Limite les actions selon rôle, dont celles des administrateurs d'établissement. |
| 10 | Portails | 4 | Valeur familles/élèves, mais dépend des données et autorisations des domaines. |
| 11 | Architecture | 5 | Suffisante pour l'évolutivité sans favoriser l'élégance technique pour elle-même. |
| 12 | Multi-tenancy | 7 | Isolation SaaS fondamentale et risque fort pour une autre école. |
| 13 | Sécurité | 8 | Protection des mineurs, accès et intégrations, score bloquant indépendant compris. |
| 14 | Intégrité données | 7 | Empêche doublons, écritures partielles et altération d'historiques. |
| 15 | Fiabilité | 6 | Reprise et sauvegarde/restauration sont requises pour une exploitation scolaire continue. |
| 16 | Offline | 5 | Connectivité intermittente et travail de présence; l'offline doit rester sécurisé. |
| 17 | Mobile | 3 | Important pour l'accès courant, mais risque couvert aussi par UX/UI et portail. |
| 18 | Interopérabilité | 4 | Migration et reprise de données facilitent l'adoption et l'absence de verrouillage. |
| 19 | Reporting | 2 | Utile au pilotage, moins prioritaire que l'intégrité de la source et des processus. |
| 20 | IA | 2 | Assistant d'aide utile, mais accessoire face aux capacités ERP fiables et auditables. |
| **Total** |  | **100** |  |

## Limites

Le poids 7 de Multi-tenancy et de Sécurité se chevauche partiellement; le poids 5 Offline croise Fiabilité et Mobile; Couverture croise les domaines; UX croise Portails. L'évaluateur doit utiliser des preuves atomiques attribuées à une seule dimension principale et autoriser un renvoi informatif non scoré dans les autres. Cette pondération est une hypothèse de produit, pas une décision déjà approuvée.
