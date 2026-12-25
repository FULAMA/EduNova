# Gouvernance, versionnement et rollback

## État par domaine

| Domaine | Historique/version constaté | Restauration constatée |
|---|---|---|
| Politique académique | migration 058 : numéro par portée, brouillon/active/archivée, immutabilité après activation, date d'effet | réactivation d'une version archivée interdite; créer une nouvelle version candidate est plus sûr |
| Frais | FeeTypeResponse.version et FeeAssignmentResponse.fee_type_version; migrations snapshot billing | compensation des opérations; rollback global/config non établi |
| Profil/logo école | migrations 049/050 et SQLiteSchoolProfileRepository écrivent before/after et acteur dans journal audit append-only | snapshot lisible en audit; action restaurer/version publiée non trouvée |
| Module personnalisé | created_at au module; created_at/updated_at aux fiches | pas de version de schéma, auteur, approbation, audit ou restauration de définition repérés |
| Bulletins | report_version, snapshot et snapshot_hash; flux prepare/publish/correct | correction par opération dédiée; bulletin publié ne doit pas être remplacé silencieusement |

## Flux cible minimal

1. Éditer une candidate typée dans le domaine; enregistrer auteur, tenant, version et version de schéma.
2. Validation serveur exhaustive et contrôles d'autorisation sur chaque action.
3. Preview pure sur dataset synthétique ou données agrégées autorisées; produire hash, version source, compteurs et avertissements.
4. Reviewer/approbateur séparé si l'impact est académique, financier, RH ou sécurité.
5. Publication transactionnelle avec numéro monotone et effective_from; journal append-only.
6. Les objets métier produits référencent la version utilisée et gardent leur snapshot.
7. Restauration = créer une nouvelle version depuis une version antérieure; jamais réécrire les transactions, bulletins ou audit.

## Import/export et compatibilité

Aucun flux général d'export/import de définitions de configuration n'a été identifié dans les sources parcourues. Une future enveloppe doit inclure tenant-neutral package, manifeste, hashes, IDs symboliques, version de schéma, dépendances et validation sans données personnelles. Import en environnement isolé d'abord; publication séparée après revue.

## Invariants d'audit

Chaque événement sensible devrait contenir actor, tenant, action, config id/version, raison, timestamp, diff minimisé, preview hash, approbateur et résultat. Les journaux d'audit ne sont pas un backup et ne justifient pas une restauration si les dépendances référencées sont manquantes.

## Verdict de gouvernance

PARTIAL / NOT_TESTED. Des modèles de version et snapshots solides existent localement, surtout académiques et finance. Pas de gouvernance transversale homogène, de compatibilité de configuration ni de rollback de configuration prouvé.
