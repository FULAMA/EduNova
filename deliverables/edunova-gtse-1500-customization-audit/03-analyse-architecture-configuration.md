# Architecture actuelle de configuration

## Constat

L'architecture observée est principalement constituée de modèles et cas d'usage propres à chaque domaine. Ce choix est plus sain qu'un sac de paramètres global pour les invariants métier, mais il ne forme pas encore une expérience unifiée de personnalisation.

| Élément cible évalué | Existant réutilisable | Écart confirmé par inspection |
|---|---|---|
| Configuration Registry | tables tenant-scoped : academic_policy_profiles, school_profiles, custom_modules, fee types | pas de registry générique, de schéma déclaré versionné ou de catalogue des versions commun |
| Policy Engine | AcademicPolicyProfile et résolveur de politique effective; règles finance dans BillingService/domain | pas d'exécution générale de politiques arbitraires; préserver les moteurs métier dédiés |
| Workflow Engine | flux codés pour admission, délibération, RH, paiement | pas de moteur de définition tenant-visible ni de graphe approuvé |
| Form/Document/Dashboard Builders | ModuleBuilder de fiche; écrans de setup; modèle fixe du bulletin et dashboard | pas de builders du cœur des modules, documents ou dashboards |
| Validation Engine | validation Pydantic, entités domaine et contraintes SQL | validation locale aux commandes, pas de validate-all avant publication de configuration multi-domaine |
| Preview/Simulation | aperçu de proposition de module avant création dans l'UI | pas de simulation d'impact sur résultats/factures avant activation de politiques |
| Audit/Rollback | school_profile_audit append-only; états/version de politique; compensations finance; snapshots bulletin | audit et restauration non uniformes; rollback académique n'est pas réactivation; modules custom sans version |
| Compatibility Layer | migrations numérotées et contrats/schemas typés | pas de version de schema de module custom ni d'outil de détection/migration de configurations obsolètes identifié |

## Architecture recommandée à challenger

Garder les configurations près de leur bounded context. Ajouter seulement une petite enveloppe commune pour les configurations publiables : tenant, kind, schema_version, version, status, effective interval, actor, source revision, hash, created/published timestamps et events d'audit. Les payloads restent typés et validés par le domaine propriétaire.

Le moteur de validation appelle des validateurs de domaine; il ne porte pas de logique de notes, facturation ou permissions. Le preview compare une version candidate avec un jeu synthétique ou une lecture pure bornée. La publication est atomique dans un domaine. Les documents déjà émis conservent leur snapshot d'origine.

## À ne pas construire

- Un langage d'expressions exécutable par l'établissement.
- Du JavaScript, SQL, HTML ou Python libre dans la configuration.
- Un mega-builder qui écrit directement dans les tables métier.
- Des workflows capables de sauter l'autorisation ou la transaction métier.
- Une fausse simulation qui modifie la base de production puis annule.
- Une option d'établissement pour désactiver tenant checks, audit, idempotence, validations serveur ou conservation obligatoire.

## Éléments établis et limites

Les sources primaires sont listées en 01 et 02. docs/architecture/EDUNOVA_TARGET_FUNCTIONAL_ARCHITECTURE_V1.md se décrit comme proposition non ratifiée; il guide l'analyse mais ne prouve pas une architecture livrée. Le registre docs/architecture/DECISIONS_ARCHITECTURALES_50.md décrit des décisions de cible, non des capacités exécutées.
