# Audit métier ciblé d’EduNova — RDC

**Date :** 19 décembre 2026  
**Périmètre :** règles de l’année scolaire, résultats et corrections, décisions annuelles, affectations d’élèves, paiements et équilibre restant dû.  
**Méthode :** lecture des cas d’usage, API et écrans concernés ; exécution de tests métier ciblés ; comparaison des fonctions décrites publiquement par des éditeurs en RDC. Les pages concurrentes sont des déclarations d’éditeur et n’ont pas été validées par un essai utilisateur.

## Résultat de la comparaison

Des solutions comme [Scolaby](https://scolaby.com/rdc) et [EDUC RDC](https://www.educrdc.com/) mettent en avant la gestion des cycles et options, la saisie des résultats, les horaires, les frais, les paiements et les échanges avec les familles. Cela confirme les attentes opérationnelles du marché, mais ne prouve ni la conformité réglementaire ni la qualité en usage réel de ces produits.

La [loi-cadre 14/004 de 2014](https://dgrad.gouv.cd/wp-content/uploads/2022/01/Loi-cadre-14-004-du-11-fevrier-2014-Enseignement-National.pdf) distingue les frais des établissements publics de ceux des établissements privés agréés. Les frais ne doivent donc pas être codés comme une valeur nationale universelle : l’établissement doit choisir le bon cadre, renseigner le barème autorisé et garder son historique. Pour le public, les décisions de montant relèvent notamment des autorités prévues aux articles 177 et 178 ; pour le privé agréé, l’article 180 prévoit une fixation par le promoteur en concertation avec les parties indiquées par la loi.

Le ministère a annoncé la reprise des cours le 1er septembre 2026 pour l’année 2026–2027 dans son [avis officiel](https://edu-nc.gouv.cd/actualites/annee-scolaire-2026-2027-une-reprise-effective-des-cours-sur-toute-l-etendue-du-territoire-national-malgre-les-defis-securitaires-et-sanitaires). EduNova doit garder les années et périodes configurables par établissement et appliquer le calendrier confirmé pour l’année concernée, plutôt que supposer des dates fixes.

## Corrections apportées

| Domaine | Écart corrigé | Comportement après correction |
|---|---|---|
| Résultats | Une correction pouvait recalculer une moyenne avec les règles par défaut au lieu de celles qui avaient servi à valider le dossier. | Le recalcul réutilise l’échelle, les seuils, le nombre d’échecs permis et l’arrondi enregistrés avec le dossier. Un dossier à évaluation par compétences n’est pas recalculé avec une formule numérique. |
| Décision de fin d’année | L’application ne proposait pas de parcours complet de conseil annuel avant la promotion. | La décision annuelle mémorise les versions des bulletins utilisés. L’année et toutes les périodes du calendrier choisi doivent être clôturées, les dossiers de chaque période doivent être validés, puis la décision motivée doit être validée. La promotion ne s’appuie que sur la dernière décision validée et l’élève admis. |
| Affectations | Une nouvelle affectation pouvait viser une classe inactive. | Création, activation et promotion exigent une classe cible active. La promotion conserve l’affectation source et refuse une seconde affectation active différente pour l’année cible. |
| Paiements | La représentation décimale SQLite pouvait perdre un solde minime après l’annulation d’un paiement très élevé. | Les soldes, arriérés et états de frais sont calculés avec des montants décimaux exacts ; une contre-écriture conserve le solde qui reste dû. |

## Règles à conserver configurables

- Les barèmes, coefficients, arrondis, périodes, décisions de passage et modèles de bulletin doivent rester paramétrables par cycle, niveau et option. Le registre métier les marque toujours à confirmer à partir des références applicables et des pièces fournies par l’école.
- Les montants doivent suivre le type d’établissement et le barème autorisé. Les montants, devise d’origine, date d’effet, exemptions et historique d’un élève ne doivent pas être réécrits lors d’une modification ultérieure.
- L’identifiant interne immuable d’un élève doit rester distinct de son matricule scolaire. Le matricule peut être absent dans les archives et ne doit pas être inventé automatiquement ; une éventuelle correspondance de dossiers exige une vérification humaine.
- Les informations familiales de santé ne sont pas nécessaires au fonctionnement courant de l’inscription. Les garder facultatives, désactivables et visibles seulement si l’école a établi un besoin précis, un accès et une durée de conservation adaptés.
- Une décision de promotion reste explicite et humaine. Le système contrôle la complétude des dossiers et applique la décision enregistrée ; il ne déduit pas automatiquement un passage de seuils non ratifiés.

## Résultats des vérifications exécutées

- **43 tests métier backend réussis**, couvrant les corrections de résultats, décisions annuelles, affectations, règles de promotion et opérations de paiement ciblées.
- **23 tests d’interface réussis** sur le parcours inscriptions et promotion annuelle ; la vérification TypeScript de l’application est réussie.
- Le fonctionnement en école réelle, les formulaires complets de tous les modules, les configurations par province/cycle et la conformité de chaque grille de résultats restent à confirmer avec des établissements pilotes et leurs documents officiels. Ce rapport ne revendique pas une certification réglementaire ni la couverture complète de tous les tests d’EduNova.

## Priorités produit qui restent ouvertes

1. Faire ratifier les grilles, périodes, décisions de fin d’année, formats de bulletin et mentions légales par cycle, niveau et option à partir d’exemples approuvés.
2. Confirmer par entretiens et essai terrain les parcours quotidiens des secrétaires, enseignants, parents et caissiers, sur téléphones et connexions faibles.
3. Valider l’import de données, le rapprochement de Mobile Money et la restauration depuis une sauvegarde avant de les annoncer comme fonctions opérationnelles.
4. Mesurer les champs réellement utilisés par l’école et supprimer ou désactiver ceux qui ne servent à aucune obligation ni tâche concrète.
