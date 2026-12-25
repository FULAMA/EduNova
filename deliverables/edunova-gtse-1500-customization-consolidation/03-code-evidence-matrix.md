# Matrice des preuves code

Niveaux employés conformément à la mission :
1. Non identifiée; 2. Documentation seulement; 3. Implémentée partiellement; 4. Implémentée mais non testée dans cette revue; 5. Testée techniquement par preuve de résultat consultée; 6. Validée dans un parcours métier réel.

**Aucun niveau 5 ou 6 n'est attribué** : les tests ont été lus statiquement mais pas exécutés, et aucun procès-verbal UAT ou mesure de production n'a été examiné. Niveau 4 n'implique pas que le périmètre soit complet.

| Capacité | Niveau/statut | Preuves identifiables | Ce que la preuve établit / n'établit pas |
|---|---|---|---|
| Academic policies | 4 — implémentée, non testée ici | src/presentation/api/routes/academic_policies.py; src/academic/application/use_cases/manage_academic_policies.py; src/infrastructure/repositories/sqlite_academic_policy_repository.py; migration_058 | drafts, version par portée, dates, activation/archivage et contraintes. Pas preview/approbation ni liaison exhaustive au résultat démontrée. |
| Année/structure/periods | 4 — implémentation par sous-domaines | routes/academic_years.py, academic_structures.py, academic_calendars.py, academic_catalogues.py; frontend setup | tâches de configuration existent; parcours sans assistance, cohérence de bout en bout et UAT non établis. |
| School profile/branding | 4 — implémenté, non testé ici | routes/school_profile.py; SchoolProfile; SQLiteSchoolProfileRepository; migration_049 et migration_050; SchoolBrandingPage.tsx | profil tenant-scoped, validations, journal before/after append-only. Pas de workflow publication/restore versionné établi. |
| Custom modules | 4 — implémenté, non testé ici | custom_modules.py; routes/custom_modules.py; migration_085; ModuleBuilder.tsx; test_custom_modules.py (non exécuté) | définition et fiches custom de même tenant avec types contraints; pas versionning schema, ACL par champ, export/restore ni modification de définition repérés. |
| Permissions/délégations | 4 — implémentées, non testées ici | routes/permissions.py; SQLitePermissionRepository; migration_066; PermissionsPage.tsx | overrides, délégation bornée, révocation et audit existent. N'implique pas qu'un builder soit protégé par permission métier fine. |
| Frais/paiements | 4 — implémentés, non testés ici | routes/billing.py; BillingService; FeeCatalogPanel.tsx; migrations 026, 027, 032, 034, 038 | types/version, frais affectés/snapshot, paiements/correction existent; simulation de politique et preuve complète de liaisons versionnelles non établies. |
| Dashboard direction | 4 — rapport spécialisé implémenté, non testé | routes/dashboard.py; GetDirectionDashboard; DashboardPage.tsx | endpoint et métriques fixes; pas de builder de widgets/vues identifié. |
| Bulletins/documents | 4 — flux implémenté, non testé | routes/report_cards.py; PrepareReportCard, PublishReportCard; ReportCard; pdf_report_card_renderer.py | version, snapshot/hash et actions métier dédiées; pas de Template Builder/configuration par école identifiée. |
| Workflow secrétariat | 4 — workflow spécialisé, non testé | routes/secretariat.py; SQLiteSecretariatWorkflowRepository; SecretariatWorkflowPage.tsx | assign/status définis; pas de builder tenant ni de preuve des transitions en exécution. |
| Notifications | 3 — intégration partielle, non testée | services Brevo/Courier/Firebase; notification service interfaces; secretariat_notifications.py; settings/container | connecteurs/services présents selon le code; ne prouve ni règles configurables par tenant, ni livraison réelle. |
| Form Builder du cœur | 1 — non identifié après recherche ciblée | ModuleBuilder et custom_modules créent seulement module/records annexes | ne prouve pas extension des formulaires élève, inscription, finance ou RH. |
| Report Builder | 1 — non identifié | routes de rapports spécialisées et frontend features; recherche ciblée | rapports prédéfinis ≠ outil de rapport configuré. |
| Registry générique/config schema compatibility | 2 — décrit comme cible, non trouvé en code parcouru | docs/architecture/EDUNOVA_TARGET_FUNCTIONAL_ARCHITECTURE_V1.md; docs/architecture/DECISIONS_ARCHITECTURALES_50.md; migrations par domaine | contrats d'intention et migrations isolées; pas de registry commun démontré. |
| Preview/simulation de changement de règle | 2 — recommandée/documentée | audit personnalisé §04/§07 et documents de campagne R4.2.5 | aucune exécution read-only d'impact barème/frais identifiée. |
| Export/import configurations et compatibilité release | 1 — non identifiés après recherche ciblée | routes custom, migrations, intégrations et docs cités | existence d'export métier n'établit pas export portable des définitions sans données. |
| Usage métier validé | 1 pour tous les domaines de personnalisation couverts | aucun UAT/registre de production consulté dans ce périmètre | absence de preuve consultée, non affirmation qu'aucun client n'utilise le produit. |

## Sources de tests existantes, non lancées

tests/unit/intelligence_platform/test_custom_modules.py; tests/integration/test_academic_policies_http.py; tests/integration/test_academic_record_http_sqlite.py; tests/unit/infrastructure/repositories/test_sqlite_school_profile_repository.py; tests/unit/infrastructure/persistence/migrations/test_migration_050_school_profile_audit.py; tests d'interface ModuleBuilder, AcademicPolicySection et permissions. Leur présence n'est pas un résultat PASS.
