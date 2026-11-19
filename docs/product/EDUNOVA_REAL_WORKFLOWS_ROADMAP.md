# EduNova — Parcours ERP scolaire et SaaS en conditions réelles

Cette feuille de route prolonge les bounded contexts et les règles métier déjà en place. Les fonctions proposées par d’autres produits servent de repères d’usage, pas d’autorisation à importer leurs règles.

## Repères observés

| Produit / capacité | Usage réel courant | Application à EduNova |
| --- | --- | --- |
| FACTS K-12 | Référentiel central élève/famille, présence, évaluations, emploi du temps et facturation | Renforcer les parcours qui reposent sur une fiche élève cohérente et des droits par rôle/établissement. [FACTS](https://factsmgt.com/au/) |
| ManageBac | Accès mobile par rôle, calendrier, échéances, classe et communication | Concevoir chaque PWA autour d’une tâche claire et de données adaptées à l’utilisateur. [ManageBac mobile](https://www.managebac.com/mobile) |
| Frappe Education | Saisie de présence en lot, liens responsables-élèves, frais et portail élève | Préférer des opérations en lot pour le personnel quand les règles et l’audit sont validés. [Présences](https://docs.frappe.io/education/student-attendance), [responsables](https://docs.frappe.io/education/guardian), [portail élève](https://docs.frappe.io/education/student-portal) |
| OpenEduCat | Échéanciers, rappels et suivi des arriérés | Distinguer suivi financier, consignation d’un contact et envoi effectif d’une notification. [Gestion financière](https://newdocs.openeducat.org/features/core/financial/) |

## Règles EduNova conservées

- Les responsables ne voient que les bulletins officiellement publiés ; pas de présence ni de finance dans ce périmètre actuel.
- La PWA professeur commence par la consultation des affectations et libellés ; aucune saisie de notes ou de présence n’est activée par cette feuille de route.
- ADMIN et DIRECTION publient et corrigent les bulletins selon les décisions déjà validées.
- Les liens responsables-élèves sont gérés par l’établissement et peuvent concerner plusieurs élèves et responsables.
- Les arriérés sont calculés à partir des obligations et paiements confirmés ; pas de pénalité automatique. USD et CDF restent distincts.
- Toute communication future doit respecter les préférences, le rôle, le destinataire autorisé et une trace de livraison/échec.

## Incréments

### Livré dans cette évolution — consignation des relances

L’espace Finance affiche les arriérés échus depuis l’API existante, leur solde par devise, le nom de l’élève lorsqu’il est chargé, et une trace des contacts manuellement effectués. L’interface indique explicitement qu’elle n’envoie pas de message. Aucun nouvel accès parent, automatisme de sanction, changement API ou migration n’est introduit.

### Livré dans la tranche suivante — journal et portails

- **Journal financier global** : consultation paginée des paiements avec filtres serveur par élève, dates et état du reçu ; USD/CDF restent séparés ; téléchargement des reçus conservé. Le contrat distingue maintenant `status` du paiement et `receipt_status` du reçu.
- **PWA professeur** : consultation des affectations du compte connecté, avec libellés résolus ou état d’indisponibilité explicite ; aucune saisie de note ou de présence.
- **PWA responsable** : consultation des seuls bulletins publiés des élèves liés ; pas de présence ni de finance.
- Tests ciblés UI et API couvrent ces parcours et les contrôles de rôle/tenant. Une recette navigateur authentifiée par rôle reste à effectuer avant le pilote.

### Prochaines tranches recommandées

1. **Centre de notifications** : préférences par événement/rôle/canal, destinataires vérifiés, modèles non sensibles, journal des tentatives et états envoyé/échoué. Les événements sont encore proposés dans le registre ; les confirmer avant de créer des déclencheurs ou d’activer un prestataire.
2. **PWA élève — dossier académique** : résultats et périodes selon les droits déjà établis ; signaux explicites pour les données indisponibles, sans fabriquer de libellé.
3. **SaaS opérateur** : après décisions commerciales, ajouter gestion des établissements, plans et quotas dans un bounded context de plateforme séparé du domaine scolaire et de sa facturation.

Chaque tranche doit garder les contrôles tenant/RBAC côté serveur, un audit métier des actions sensibles et des tests sur base isolée. Les accès PWA et canaux externes restent conditionnés aux règles métier déjà approuvées.
