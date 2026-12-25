# Critères d'acceptation et preuves de clôture

Ce document consolide les gates. Les valeurs métier, seuils et délais doivent être signés par leurs propriétaires avant de les inscrire comme assertions.

## Contrat de configuration

- Les définitions sont bornées, typées, locataires et versionnées; un package inconnu/extra-field est rejeté.
- Le tenant provient du contexte d'identité serveur. Les ID d'un autre tenant donnent refus opaque sans fuite.
- Le serveur vérifie permission à chaque commande. Preview ne donne aucun droit de publication.
- Les configurations avec effet métier ont auteur, version, date d'effet, acteur d'approbation selon matrice et journal append-only.
- Les transitions interdites et conflits concurrentiels sont explicites; aucune écriture partielle après échec.

## Aperçu et publication

- Preview est pure/read-only : la comparaison avant/après est stable pour même version et même seed; DB/ledger/bulletins restent identiques après preview.
- L'approbateur voit diff, portée, compteurs, règles, avertissements et hash; changer la candidate invalide l'approbation/preview.
- Une nouvelle publication ne remplace pas les anciens reçus, paiements, résultats ou snapshots.
- Une policy active peut être archivée selon workflow, mais le retour se fait par nouvelle version monotone; aucun ancien état n'est réécrit.

## Compatibility

- Le preflight identifie chaque config et schema version de chaque tenant autorisé sans sortir ses données.
- Dry-run N→N+1 est sans écriture; incompatibilité donne config IDs, cause et remediation, et empêche déploiement concerné.
- Export/import n'inclut ni données élèves, ni secrets, ni compte d'origine; import staging ne publie rien.
- Rollback code et version config sont testés séparément et ne détruisent pas l'audit.

## UX

- Un agent scolaire ordinaire accomplit son travail journalier sans voir les contrôles avancés.
- Admin novice termine année scolaire + branding + une policy simple sans développeur et sait expliquer effet/portée et état publié.
- Écran clavier et mobile lisible, erreur récupérable, confirmation uniquement après succès serveur.
- Mesures UAT incluent taux de réussite, besoin d'aide, temps/erreurs, accessibilité et compréhension des effets; seuils à ratifier produit.

## Preuves selon type de validation

1. Tests unitaires pour règles de schéma/policy.
2. Intégration DB jetable pour transaction, version, audit et rollback.
3. API HTTP pour tenant, permissions, race, idempotence et errors.
4. Navigateur réel pour parcours, responsive, clavier et messages.
5. UAT métier signé pour policy/frais/inscription/bulletin.
6. Usage réel mesuré après privacy/legal et release : nécessaire au niveau 5 de la grille proposée.

Chaque preuve est attachée à un commit/build, environnement, dataset/seed hash, scénario, version de config, acteur/permission, oracle, résultat, reviewer et date. Un fichier de test sans résultat ne suffit pas.

## Gates P0 et blocage global

Ne pas ouvrir publication autonome de politique académique ou financière jusqu'à preuve du lien version→effet, permission/approbation, preview, non-rétroactivité, isolation et reprise. Une fuite inter-tenant, double paiement, perte d'un record ou restauration invalide force FAIL indépendamment d'un score.
