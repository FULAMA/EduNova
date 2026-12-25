# Audit personnalisation — cadrage et périmètre

Date de l'audit : 2026-12-25. Branche/HEAD contrôlés au début et à la fin selon le rapport final.

## Question CTO

EduNova permet-il aujourd'hui à une école d'adapter son fonctionnement sans développeur, avec un mode simple pour les tâches quotidiennes, un mode configuration pour les responsables métier et un mode avancé avec des garde-fous ?

## Méthode

- Inspection statique de code backend, frontend, migrations, contrats et tests existants. Aucun test n'a été lancé.
- Revue des 15 documents GTSE-1500 et 9 documents R4.2.5 publiés au commit 99e8029, ainsi que des décisions ratifiées EDN-ARCH-001 et de l'architecture cible V1.
- Toute observation de code cite un chemin et un symbole ou artefact identifiable. Une route ou un test présent n'est pas assimilé à une preuve d'exécution en production.
- Étiquettes : OPERATIONAL = preuve d'exécution ou de recette existante consultée; PARTIAL = implémentation ciblée mais couverture incomplète; SIMULATED = scénario de démonstration; DOCUMENTED = conception seulement; NOT_CONFIGURED = mécanisme présent sans configuration démontrée; BROKEN = défaut démontré; NOT_TESTED = pas de preuve d'exécution dans cette mission; NOT_FOUND = non identifié après recherche documentée.

## Périmètre

1. Configuration académique.
2. Configuration financière, RH et administrative.
3. Expérience quotidienne et personnalisation.
4. Constructeurs et automatisations.
5. Gouvernance, historique, approbation, aperçu et restauration.
6. Sécurité, tenant et maintien des invariants.
7. Compatibilité, mises à jour, exportabilité et maintenance.

## Limites

Pas de démarrage d'application, de base inspectée, d'appel API, de navigateur, de test ou de charge. Aucun résultat ne certifie la production. Le dépôt ne permet pas de conclure à la facilité réelle sans observation utilisateur. Une recherche statique ne prouve pas l'absence absolue d'un mécanisme; NOT_FOUND signifie qu'aucun point d'entrée pertinent n'a été identifié dans les chemins parcourus.

## Références primaires

- Backend custom : src/presentation/api/routes/custom_modules.py, src/intelligence_platform/application/custom_modules.py, migration_085_custom_modules.py.
- Politique académique : routes/academic_policies.py, ManageAcademicPolicies, SQLiteAcademicPolicyRepository, migration_058_academic_policy_profiles.py.
- Profil/logo : routes/school_profile.py, SchoolProfile, SQLiteSchoolProfileRepository, migrations 049 et 050.
- Permissions : routes/permissions.py et SQLitePermissionRepository.
- Paiements, RH, bulletins et dashboard : routes/billing.py, routes/hr.py, routes/report_cards.py, routes/dashboard.py et leurs use cases.
- Décisions : docs/decisions/DECISIONS_RATIFIEES_AUTONOMIE_ETABLISSEMENTS_2026-11-01.md.

## État initial observé

Branche codex/adr-002-003-004-implementation; HEAD 99e802968b82505cfd439fe55d99d4717a8db42a. Le dossier de sortie était absent. Des chemins non suivis préexistants ont été recensés et préservés; leur liste figure dans 15-decision-cto-et-verdict.md.
