# Sécurité et isolation tenant de la personnalisation

## Contrôles identifiables dans le code

- custom_modules.py fixe le TenantContext côté dépendance; CustomModules requête la table avec tenant_id et la migration 085 porte des clés/foreign keys composées sur tenant/module. references() n'utilise que des requêtes de source fixes.
- routes/custom_modules.py protège tout le routeur par ADMIN ou DIRECTION. Aucun permission key par module ou champ ne ressort de ce contrat.
- permissions.py et SQLitePermissionRepository vérifient les rôles/tenant, auditent overrides/délégations, limitent la durée des délégations et refusent la délégation de permissions de gestion.
- academic_policies.py scope toutes les lectures/écritures par tenant et migration 058 impose foreign keys / scope / champs de policy contraints.
- SchoolProfile valide couleurs/logo (MIME listé, base64, limite 1 Mo); routes school_profile exposent mutations à ADMIN/DIRECTION; migration 050 protège audit contre update/delete.

## Risques à valider

1. Custom modules autorise les deux rôles ADMIN et DIRECTION sur le catalogue et les fiches; vérifier le besoin de cloisonnement des données de santé, RH ou mineurs. Un champ libre peut contenir des données sensibles sans classification ni politique par champ identifiées.
2. Aucun contrôle d'accès granulaire aux fiches custom n'est visible dans les routes; la validation par tenant ne suffit pas à limiter le domaine métier.
3. ModuleDefinition contrôle types et longueur, mais audit statique ne démontre pas les quotas de nombre d'enregistrements, abus par fréquence, revue de contenu ou conservation.
4. La proposition IA facultative accepte un consentement tenant et filtre des classes de données; ne pas lui envoyer valeurs de dossiers. Toute génération reste une proposition revue par humain.
5. Le champ logo accepte une chaîne URL jusqu'à 500 caractères quand elle n'est pas un data URI admis; examiner plus tard le chargement externe/rendering, CSP et SSRF selon l'usage. Pas de défaut d'exploitation démontré ici.
6. Deux administrateurs modifiant simultanément une configuration : politique académique transactionnelle BEGIN IMMEDIATE; module create unique sur tenant/name; l'édition concurrente de fiches n'a pas de version attendue dans le contrat observé.
7. Révocation en cours de modification : mutation serveur doit recalculer l'autorisation au commit, pas réutiliser une permission mise en cache côté interface.

## Invariants non négociables

Tenant résolu par serveur; authz à chaque read/write/export; refus fermé; schéma d'entrée whitelist; aucune expression/script/exécution arbitraire; configuration sensible protégée par permission indépendante; diff et approbateur audités; secrets hors valeurs d'établissement; limites de taille et débit; pas de donnée mineur dans preview IA externe.

## Statut

Contrôles de code présents : PARTIAL. Isolation adverse complète, sécurité des uploads/exports, concurrence, révocation, tests XSS/injection et données sensibles : NOT_TESTED dans cette mission. Pas de vulnérabilité critique démontrée par simple lecture; les lacunes ci-dessus sont des risques à vérifier, non des exploits exécutés.
