# Plan de validation progressif

Plan indicatif; cette mission n'autorise aucune campagne ni changement. Chaque phase exige une autorisation et un environnement isolé avant exécution.

| Phase | But | Activités et preuves | Gate |
|---|---|---|---|
| V0 — décisions | fermer règles tenant/métier/privacy | RACI, données permises, D1/D2 et règles locales sourcées | école/produit/sécurité/legal valident |
| V1 — inventaire dynamique autorisé | confirmer les observations source | tests unitaires/intégration/API tenant-isolation et versions dans DB jetable | aucun test sans DB disposable certifiée |
| V2 — contrats | définir version/permission/approbation et compat | schémas, statuts, erreurs, concurrency, audit, rollback sans migration | revue Architecture + domaine |
| V3 — académie/finance | éprouver preview et historique | synthétique, avant/après, publication, versions et invariants reçu/bulletin | approbation métier |
| V4 — sécurité | attaquer les frontières | deux tenants, non autorisé, revoke race, données sensibles, injection et quotas | revue sécurité |
| V5 — UX | observer modes 1/2/3 | scénarios sur téléphone bas de gamme, réseau lent, clavier, compréhension/taux de succès | utilisateurs ordinaires + admins |
| V6 — compatibilité | tester changements de schéma | export, import, dry-run N→N+1, config obsolète, recovery | ops/DB signoff |
| V7 — usage réel | mesure opt-in | au moins deux écoles/deux releases, adoption, erreurs, temps, support/incidents | privacy/legal/CTO approuvent score |

## Matrice de preuves minimale

Chaque observation future porte commit/build, scénario ID, seed hash, env, tenant, acteur/permission, version config, request/response ou capture, résultat attendu/observé, trace d'audit, reviewer et date. Séparer tests composant, unitaires, intégration, API HTTP, navigateur réel et usage réel observé.

## Arrêt immédiat

Stopper si cible n'est pas jetable, si des identifiants/secrets ou données établissement réels apparaissent, si une migration touche une base persistante, si un fichier local préexistant serait écrasé, si fuite inter-tenant ou corruption est suspectée, ou si un test demande démarrage/arrêt d'un service non autorisé.

## Couverture

Mapper les 20 scénarios de 10 aux phases V1–V7. Aucun scénario ne passe grâce à une route existante seule. Les PASS dynamiques ultérieurs demandent résultat et assertion vérifiables, pas juste test présent.
