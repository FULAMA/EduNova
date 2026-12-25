# Backlog priorisé de personnalisation

## Convention de priorité

P0 = gate avant d'élargir une capacité à effet financier, académique ou tenant; P1 = nécessaire à une autonomie sûre en prochain cycle; P2 = valeur ciblée après fondations; P3 = différable tant que le besoin n'est pas confirmé. P0 ne signifie pas qu'une exploitation ou corruption a été constatée.

## Lot EXIST — corrections/achèvement de fonctions existantes

### EX-01 — Référencer la politique réellement appliquée
- Besoin/problème : savoir quelle policy a servi à un calcul; migration 058 et AcademicPolicyProfile versionnent la policy, mais audit §04 indique que le lien policy→chaque résultat/bulletin n'est pas confirmé.
- Preuve : src/academic/domain/policies/academic_policy_profile.py; src/infrastructure/repositories/sqlite_academic_policy_repository.py::resolve_effective_policy; src/academic/domain/entities/report_card.py; src/infrastructure/repositories/sqlite_report_card_repository.py.
- Résultat/utilisateurs : résultat et bulletin portent la version/portée/effective date qui les ont produits; direction, enseignant, secrétariat.
- Priorité : P0 avant publication auto de nouvelles règles. Dépendances : décision D1, modèle policy ratifié, stratégie snapshots. Risques : migration historique ou coût de lien.
- Acceptation : nouvelle policy n'altère aucun résultat historique; calcul identique et version source stockée; deux tenants/années restent isolés; changement concurrent produit conflit explicite.
- Simulation : SIM-02/03/04. Preuve de clôture : tests API+intégration jetables, comparaison snapshots avant/après et UAT direction. Complexité indicative : L.

### EX-02 — Sécuriser le cycle de vie des frais avant personnalisation
- Besoin/problème : auditer de bout en bout l'auteur, le reviewer, la publication, le snapshot et la correction; il existe des versions et affectations, mais l'approbation différenciée et preview ne sont pas établies.
- Preuve : src/presentation/api/routes/billing.py::create_fee_type/publish_fee_type/assign_fee_type; BillingService; migrations 026/027/032/034/038.
- Résultat/utilisateurs : toute publication/assignation explique portée, devise, échéance, nombre d'élèves et effet; paiements/reçus historiques immuables.
- Priorité : P0 avant nouveaux automatisms financiers. Dépendances : règles d'approbation école, finance/legal, définition devise et exemption. Risques : double facturation, montant rétroactif.
- Acceptation : invalide refusé atomiquement; frais affecté référence version et snapshot; replay idempotent; correction compensatoire auditée; publication exige capacité serveur convenue.
- Simulation : SIM-05. Preuve : suite API/DB disposable, rapprochement totaux et revue comptable. Complexité : L.

### EX-03 — Encadrer les modules personnalisés existants
- Besoin/problème : migration 085 stocke fields_json sans schema_version/status/version; routes/custom_modules.py donne les mêmes actions de lecture/écriture aux deux rôles ADMIN et DIRECTION.
- Preuve : src/infrastructure/persistence/migrations/versions/migration_085_custom_modules.py; src/presentation/api/routes/custom_modules.py; src/intelligence_platform/application/custom_modules.py::create/save_record.
- Résultat/utilisateurs : modules identifiés comme annexes, schéma versionné, suppression/archivage et données sensibles gérés explicitement.
- Priorité : P0 pour recueillir données sensibles; P1 avant généraliser. Dépendances : classification et politique de rétention par école. Risques : exposition mineurs, migration destructive.
- Acceptation : les champs sensibles sont refusés ou soumis à ACL/notice; update concurrency impose version attendue; aucun tenant voisin n'est renvoyé; archive conserve l'historique; migration dry-run compatible.
- Simulation : SIM-07/15. Preuve : tests adversariaux HTTP et migration jetable, revue privacy. Complexité : L.

## Lot GOV — sécurité et gouvernance

### GOV-01 — Matrice config: créer/modifier/revoir/publier/exporter/restaurer
- Besoin/problème : routes de politiques et profil s'appuient sur ADMIN/DIRECTION; RBAC fin existe ailleurs mais n'est pas appliqué uniformément à chaque opération custom.
- Preuve : routes/academic_policies.py; routes/school_profile.py; routes/custom_modules.py; routes/permissions.py; SQLitePermissionRepository.
- Résultat : matrice par domaine avec séparation des tâches, délégations limitées, révocation effective, raisons et événements d'audit.
- Utilisateurs : direction, secrétariat, finance, RH, sécurité. Priorité : P0. Dépendances : décisions produit/école D1/D2 et RACI. Risques : verrouillage de l'admin légitime ou self-approval.
- Acceptation : chaque route passe des cas allow/deny; l'auteur ne peut pas s'auto-approuver lorsque requis; révocation pendant une commande est linéarisée; audit indique actor/config/version/action, pas PII inutile.
- Simulation : SIM-08/09/15. Preuve : matrice d'accès signée + tests HTTP négatifs/positifs. Complexité : M.

### GOV-02 — Audit append-only et restauration non destructive
- Besoin/problème : school profile a audit immuable; d'autres paramètres n'ont pas le même historique/restore. Un audit n'est pas un backup.
- Preuve : migration_050_school_profile_audit.py et SQLiteSchoolProfileRepository.save; migration_058; migration_085.
- Résultat : conserver version et motif, possibilité de publier nouvelle version copiée d'une ancienne, aucune réécriture transactions/bulletins.
- Priorité : P1. Dépendances : GOV-01, durées de conservation D2, opérateur/backup. Risques : oubli d'un contenu sensible dans les diffs; conservation excessive.
- Acceptation : événements non modifiables, restauration crée version monotone, version courante/historique et objets émis inchangés; restauration exercise isolé.
- Simulation : SIM-13. Preuve : comparaison de hashes, audit, export/import recovery et UAT. Complexité : L.

### GOV-03 — Concurrence et révocation pendant édition
- Problème : custom_module record update n'a pas de version attendue dans son contrat; policy repository emploie BEGIN IMMEDIATE mais conflit UX/API complet non démontré.
- Preuve : routes/custom_modules.py::update_record; CustomModules.save_record; SQLiteAcademicPolicyRepository.update_draft_profile; SQLitePermissionRepository.revoke_delegation.
- Résultat : version/ETag, conflits visibles et check autorisation au point de commit.
- Priorité : P1. Dépendance : choix de concurrence/transaction pour SQLite et PostgreSQL. Risque : dernière écriture qui masque le changement.
- Acceptation : deux éditeurs ne perdent pas une modification; après révocation, mutation non encore validée échoue; logs/audit cohérents.
- Simulation : SIM-09 + test de course dédié. Preuve : test multi-client DB jetable. Complexité : M.

## Lot UX — simplification et accessibilité

### UX-01 — Assistant de configuration en parcours simple
- Besoin/problème : écrans de setup distincts, aucune UAT démontrée; administrateur novice peut perdre ordre et conséquences.
- Preuve : frontend/src/features/setup/AcademicSetupPage.tsx, AcademicPolicySection.tsx, SchoolBrandingPage.tsx, FinancePage.tsx.
- Résultat : guide étape par étape, progression, prérequis, brouillon, reprise, aperçu et lien vers mode avancé.
- Utilisateurs : ADMIN établissement non technique et direction. Priorité : P1. Dépendances : modèles de policy / validation. Risques : masquer une erreur ou faire croire qu'une étape est validée.
- Acceptation : tâches observées sans aide développeur; messages clairs; brouillon conservé; aucun bouton annonce publication tant que serveur n'a pas confirmé.
- Simulation : SIM-01/02/05. Preuve : sessions UAT avec enregistrement des taux de réussite/erreurs et tests clavier/mobile. Complexité : M.

### UX-02 — Explicabilité et prévention des erreurs
- Besoin : expliquer différence champ annexe/champ officiel, portée tenant, effet rétroactif, approbateur et rollback.
- Preuve : ModuleBuilder.tsx montre une proposition éditable; l'inventaire UX ne révèle pas preview commune.
- Résultat : résumé lisible avant changement, validation en langage utilisateur, impacts et warnings actionnables.
- Priorité : P2. Dépendance : preview/contrat domaine. Risque : surcharge d'écran ou fausse assurance.
- Acceptation : 5 profils distincts identifient quoi change et sur quelles données sans assistance; écran accessible et responsive.
- Simulation : SIM-02/07/11. Preuve : protocole UAT, captures et critères d'accessibilité. Complexité : M.

## Lot NEW — nouvelles capacités métier

### NEW-01 — Champs custom intégrés, limités aux formulaires autorisés
- Problème : ModuleBuilder ne modifie pas l'inscription ni le registre élève.
- Preuve : ModuleBuilder.tsx et custom_modules.py; aucun extension schema du cœur identifiée.
- Résultat : champs non sensibles, exportables, indexés s'ils sont approuvés, versionnés et isolés dans un formulaire métier autorisé.
- Priorité : P2 après GOV-01/EX-03. Dépendances : type de champ, classification, accessibilité, recherche/exports et rétention. Risque : PII/santé, migration, fragmentation.
- Acceptation : validation backend, affichage par permission, compatibilité migration, aucun champ qui contourne champs obligatoires ou unicité métier.
- Simulation : SIM-06/15. Preuve : API/UI tests + UAT secrétariat + export de données. Complexité : L.

### NEW-02 — Constructeurs dashboard/rapport/documents
- Problème : capacités prédéfinies et renderer fixe; pas de configurateur identifié.
- Preuve : routes/dashboard.py, GetDirectionDashboard, report_cards.py, pdf_report_card_renderer.py, finance report routes.
- Résultat : choisir uniquement projections/variables approuvées; documents historiques immuables; export contrôlé.
- Priorité : P3. Dépendance : inventaire de demandes client, RBAC, catalogue de données. Risques : requêtes coûteuses, fuite de champs.
- Acceptation : aucune requête ni variable arbitraire; tenant et permission testés; snapshot historique exact; limite coût/volume.
- Simulation : SIM-06. Preuve : prototype domain-approved, tests de champ refusé/tenant et UAT. Complexité : XL.

### NEW-03 — Workflow/notification rules builders spécialisés
- Problème : statuts et notifications codés; providers ne sont pas un moteur de règles.
- Preuve : routes/secretariat.py, SQLiteSecretariatWorkflowRepository, integrations notification services.
- Résultat : templates versionnés par workflow, états autorisés en allowlist, notifications observables avec UNKNOWN explicite.
- Priorité : P3, pas de conception générique avant cas clients. Dépendances : états métier ratifiés et idempotence provider. Risques : bypass de transition, spam, double envoi.
- Acceptation : transitions impossibles refusées; publication isolée; retries idempotents; no-provider/UNKNOWN explicites; audit complet.
- Simulation : SIM-14 + tests d'échec. Preuve : tests API, intégration provider sandbox et UAT métier. Complexité : XL.

## Lot ARCH — améliorations d'architecture bornées

### ARCH-01 — Enveloppe de versions et rapport de compatibilité
- Problème : versions hétérogènes et pas de schema_version custom.
- Preuve : migration_058 vs migration_085, fee snapshots, migrations versionnées.
- Résultat : métadonnées version/schema/effect/hash standard, payloads restent détenus par domaines, rapport pré-déploiement.
- Priorité : P1. Dépendances : choix PostgreSQL/SQLite, compatibilité migrations, release process. Risques : abstraction prématurée.
- Acceptation : migration N→N+1 dry-run non mutante; inconnue incompatibilité bloque; versions N/N+1 coexistence; pas de registry de règles opaque.
- Simulation : SIM-14. Preuve : campagne migration disposable, review architecture et rapport attaché. Complexité : L.

### ARCH-02 — Preview/validation par domaine
- Problème : validateur local existe, impact d'un changement sur résultats/frais non simulé.
- Preuve : AcademicPolicyProfile validations, BillingService, API create/activate.
- Résultat : preview en lecture seule, diff de sortie métier, hash de dataset/config, approbation.
- Priorité : P0 pour policy/frais modifiés en libre-service. Dépendance : version liée aux opérations + données autorisées. Risque : simulation fausse ou données réelles exposées.
- Acceptation : aucune écriture, résultat déterministe, dataset identifié, preview révoquée si config source change, tenant vérifié.
- Simulation : SIM-03/05/11/12. Preuve : DB diff vide + calculs de référence + security test. Complexité : L.

### ARCH-03 — Export/import sûr de config
- Problème : portabilité/restauration de config non identifiées; ne pas inclure données.
- Preuve : routes custom et settings, absence d'endpoint config package ciblé.
- Résultat : manifeste signé/hashé avec versions et IDs symboliques, preview d'import sans écritures.
- Priorité : P2. Dépendances : ARCH-01, privacy/legal, remappage. Risques : secrets/PII et collision.
- Acceptation : export sans records ni secret; import rejette schéma inconnu, collision et tenant ID d'origine; staging isolé; publication séparée.
- Simulation : SIM-15. Preuve : rapport de diff/hash et test d'isolation. Complexité : L.

## Lot DOC — correction du dossier de notation

### DOC-01 — Corriger les totaux de la grille
- Problème/preuve : GTSE grille pèse 105; complément indique 100 et sous-total autres 15 incorrect.
- Résultat : grille additive cohérente validée par propriétaire produit, historique intact.
- Priorité : P1 documentaire avant tout score partagé. Dépendance : décision produit sur politique de pondération. Risque : changer silencieusement la comparaison historique.
- Acceptation : somme ancienne/nouvelle calculée et revérifiée par second reviewer; tableau expose poids antérieurs, nouveaux et delta; aucune note produit calculée.
- Simulation/preuve : vérification arithmétique indépendante et revue du document; aucun test technique requis. Complexité : S.

Effort S/M/L/XL = ordre indicatif de portée/incertitude, pas estimation de calendrier. La classification et les preuves de chaque entrée doivent être revalidées au démarrage de tout lot.
