# Architecture cible recommandée — à valider, non implémentée

## Principe

Un contrôle commun et léger; des configurations et règles propres aux bounded contexts. La personnalisation ne devient pas une couche d'exécution de code.

## Composants et frontières

1. **Config envelope/registry** : index tenant-scoped et schéma/version/status/effective range/hash. Il ne contient pas toutes les règles métier comme JSON opaque.
2. **Policy modules** : validation et décision restent dans les domaines academic, billing, HR, documents et identity.
3. **Workflow spécialisé** : liste blanche d'étapes/branches propres à un workflow; aucune transition qui appelle une mutation sans use case métier et autorisation serveur.
4. **Builders bornés** : formulaires administratifs non sensibles, documents via champs autorisés, dashboards via catalogue de projections; pas d'éditeur SQL/HTML/JS.
5. **Validation engine** : compose validators typés, compatibilité de versions, unicité, dépendances, droits et invariants. Rien n'est écrit en preview.
6. **Preview/simulation** : données synthétiques par défaut; données réelles seulement sous accès autorisé, agrégées/minimisées, sans persistance et sans envoi externe.
7. **Publication et audit** : commande transactionnelle, approbateur optionnel/obligatoire selon risque, événement append-only et référence de version attachée aux opérations produites.
8. **Compatibility layer** : manifests et migrate dry-run, rapport de compatibilité pour release, version précédente conservée.

## Ce qui existe et peut être réutilisé

TenantContext et permissions serveur; AcademicPolicyProfile, tables versionnées et contraintes; snapshots de frais et bulletins; SchoolProfile et school_profile_audit; composant ModuleBuilder limité; migrations versionnées; routes et schemas FastAPI. Sources détaillées dans 02–09.

## Ce qui doit être renforcé

Auteur/approbateur/version/version de schéma/date d'effet cohérents; liaison politique appliquée→résultat; read-only preview; audit des modifications custom; concurrence et version attendue; quota; matrice sensibilité/accès; validation de compatibilité à chaque release.

## Ce qui manque

Registre transverse; registre tenant des configs; preview financière/académique; restore; export/import sûr; compatibility report; builders spécialisés; user research.

## À ne pas construire

Un constructeur universel capable de modifier entities métier, privilèges ou bases; plugins/scripts arbitraires; champs sans classification pour données enfants; règles financières cachées; rollback destructif; duplication de l'école comme second tenant; customisation qui produit un fork par client.

## Décision ouverte d'architecture

Le registry peut être une table de métadonnées ou des tables dédiées par domaine avec index commun. Ne pas choisir avant comparaison de transactionnalité, compatibilité multi-SQLite/PostgreSQL, coûts de migration, recherche et gouvernance. La recommandation minimise le nouveau noyau et préserve les modèles dédiés.
