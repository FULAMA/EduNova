# Arbitrage architectural

Les verdicts indiquent l'utilité produit selon les preuves disponibles, pas une autorisation d'implémentation. Les composants restent spécialisés, testables et soumis aux frontières de domaines.

| Composant | Verdict | Motif et réutilisation |
|---|---|---|
| Registry | À ÉTUDIER | Besoin d'inventaire/version commun réel, mais tables dédiées existent. Étudier enveloppe de métadonnées minimale, ne pas transférer les règles ou payloads dans un JSON générique. |
| Policy Engine | À RÉUTILISER DANS L'EXISTANT | AcademicPolicyProfile/resolve_effective_policy et politiques de BillingService suffisent comme bases. Renforcer l'association à la version appliquée; aucun DSL universel. |
| Workflow Engine spécialisé | NÉCESSAIRE PLUS TARD | Les statuts métier existent dans secrétariat, RH, admission, délibération. D'abord formaliser transitions/permissions; builder seulement si demandes récurrentes justifiées. |
| Form Builder | À RÉUTILISER DANS L'EXISTANT | ModuleBuilder est un constructeur de fiches annexes. Étendre aux formulaires officiels uniquement par schémas typés, liste blanche, classification et tests domaine. |
| Report Builder | NON JUSTIFIÉ | Pas de besoin client documenté dans ces preuves; rapports spécialisés existent. Commencer par filtres prédéfinis avant un builder. |
| Dashboard Builder | NÉCESSAIRE PLUS TARD | Dashboard direction fixe présent. Permettre préférences/widgits d'un catalogue borné après tests de permissions et d'usage. |
| Notification Rules Builder | NÉCESSAIRE PLUS TARD | Providers/notifications existent, mais règles livrées par événement/domaines. Étudier après contrat retries/UNKNOWN/consentement. |
| Validation pré-publication | NÉCESSAIRE MAINTENANT | Pydantic/domain/SQL validations existent localement; il manque une vérification explicite avant activer une policy/frais et lien à l'effet historique. Garder les validateurs dans leur domaine. |
| Simulation/preview | NÉCESSAIRE MAINTENANT | Aucune simulation d'impact de barème/frais identifiée. La preview pure et bornée permet l'autonomie sans écriture cachée. |
| Publication/versionnement | NÉCESSAIRE MAINTENANT | Version académique et frais existent; formaliser l'état candidat/publication, acteur, approbateur et version attachée à l'effet, domaine par domaine. |
| Audit et rollback | NÉCESSAIRE MAINTENANT | Journal profil append-only et snapshots locaux existent, mais pas uniformes. Restaurer en créant une nouvelle version; ne pas effacer les effets métier. |
| Compatibilité versions SaaS | NÉCESSAIRE PLUS TARD | Une version de schéma custom et un dry-run doivent précéder l'extension du nombre de configurations. Coût plus large, à commencer avec migration de config simple et rapport. |

## Forme la plus petite utile

Pas un moteur unique. Étendre les APIs/models des domaines concernés avec un protocole commun de métadonnées et d'évidence, un validator de domaine, une preview pure et une commande de publication. Un workflow spécialisé peut réutiliser le protocole sans exposer un graphe universel.

## Décisions avant code

Établir exigences de release, modèle transactionnel, SQLite/PostgreSQL, volume de configurations, approbation et critères non-rétroactifs; comparer tables de domaine à enveloppe de registry; rejeter toute abstraction si elle ajoute duplication ou rend les invariants moins lisibles.
