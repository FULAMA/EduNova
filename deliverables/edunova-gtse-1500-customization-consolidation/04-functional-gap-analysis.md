# Analyse des écarts fonctionnels

## Synthèse par domaine

| Domaine | État source | Écart qui empêche autonomie contrôlée | Priorité proposée |
|---|---|---|---|
| Établissement/branding | Profil + branding, route et audit avant/après | pas de versions/restauration et preview dans l'interface identifiés | P1 |
| Année/structure | Routes et formulaires spécialisés | guide d'ensemble, dépendances visibles, validation cohérente de fin de setup non prouvés | P1 |
| Politiques académiques | DRAFT/ACTIVE/ARCHIVED, version, dates et contraintes | preview, approbation indépendante, rattachement politique aux calculs, stratégie de restauration | P0 pour nouvelle publication libre; pas de corruption démontrée |
| Finance | Fee types versionnés, assignations snapshots, opérations dédiées | preview de changement de frais, approbation différenciée, preuve exhaustive de version dans toutes écritures/exports | P0 gate de toute nouvelle automation; pas de double paiement reproduit |
| RH/paie | fonctions RH et permissions ciblées | règles légalement configurables, protection différentielle et historique de configuration | P1; paie locale à ratifier |
| Champs personnalisés | fiche annexe libre limitée | aucun champ natif cœur; classification, ACL fine, limites, schéma versionné, audit/restore/export à définir | P0 pour données sensibles; P2 pour champ simple non sensible |
| Permissions | RBAC, overrides, délégations | mapping des actions configure/review/publish/export/restore; révocation et édition simultanée | P0 avant publication de policies avancées |
| Workflow | transitions métier codées | UX configuration et approbation réutilisables sans contourner use cases | P2 puis preuve avant builder |
| Dashboard/rapports | données et agrégations prédéfinies | choix de widgets, filtres/vues autorisés, définitions de données | P3 si usage non démontré |
| Documents/bulletins | snapshot versionné, renderer métier | personnalisation bornée template + preview; aucun template builder trouvé | P2, après protection de l'historique |
| Notifications | adaptateurs/providers identifiés | règles utilisateur/tenant, retries/UNKNOWN, permissions et preuves de livraison | P2, seulement événement par événement |
| Compatibilité/portabilité | migrations DB et schémas locaux | version de schéma de config, dry-run, dépréciation, export/import tenant-neutral | P1 pour toute config stable |

## Modes de personnalisation autorisables à terme

- Autoriser : valeurs de politique typées, dates d'effet, catalogues, champs non sensibles clairement séparés, modèles utilisant une liste de variables autorisées, dashboard à partir de requêtes approuvées.
- Interdire : code, SQL, expression arbitraire, changement de permission, contournement de validation métier, formule libre de paie/frais, journalisation de PII en clair, mutation rétroactive.
- Toujours distinguer « ajouter une fiche annexe » de « modifier le formulaire du registre officiel ».

## Inconnues qui exigent une preuve

1. Quelle version de policy a calculé chaque résultat et quelles branches prennent une politique effective.
2. Résistance de l'isolation tenant sur toutes lectures, liens, cache, exports et API custom.
3. Résultat d'une révocation pendant la publication, d'éditions concurrentes et d'un changement de base/serveur.
4. Restaurabilité réelle des journaux, configurations et snapshots.
5. Facilité des opérations pour une personne ordinaire et accessibilité mobile.

Les risques et étapes sont détaillés en 10, 11 et 12. Une priorité P0 est un gate de conception avant d'ouvrir la capacité, pas la preuve d'un incident existant.
