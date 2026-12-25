# Inventaire des capacités existantes

Les statuts décrivent les preuves consultées, pas un résultat de test. Une implémentation source sans exécution est notée PARTIAL / NOT_TESTED.

| Capacité | Statut constaté | Preuve identifiable | Limite qui empêche le statut opérationnel |
|---|---|---|---|
| Années, structure et périodes | PARTIAL / NOT_TESTED | routes/academic_years.py; academic_structures.py; academic_catalogues.py; frontend setup sections | configuration par écrans et routes distinctes; pas de parcours de simulation UAT observé |
| Politiques académiques versionnées | PARTIAL / NOT_TESTED | migration_058; ManageAcademicPolicies; AcademicPolicySection.tsx | brouillon/activation/archivage; pas de prévisualisation d'impact ni réactivation/rollback |
| Barème / seuils | PARTIAL / NOT_TESTED | AcademicPolicyProfile et academic_policies.py | paramètres bornés; calcul/délibération et modèle de bulletin ne sont pas un constructeur générique |
| Frais et échéances | PARTIAL / NOT_TESTED | routes/billing.py; BillingService; FeeCatalogPanel.tsx | catalogue versionné et affectations; aucun constructeur de politique financière général identifié |
| Paiements et corrections | PARTIAL / NOT_TESTED | BillingService et routes/billing.py | opérations métier spécifiques; ne pas exposer en champs ou règles arbitraires |
| Logo et identité visuelle tenant | PARTIAL / NOT_TESTED | SchoolBrandingPage.tsx; SchoolProfile; routes/school_profile.py; migrations 049/050 | paramètres limités; audit immutable repéré, mais pas de version applicative/restauration/UI vérifiée |
| Modules personnalisés | PARTIAL / NOT_TESTED | custom_modules.py; migration_085; ModuleBuilder.tsx | création de modules et fiches libres tenant-scoped; pas édition du schéma après création, suppression, approbation, export ou historique de versions identifié |
| Permissions / délégations | PARTIAL / NOT_TESTED | routes/permissions.py; SQLitePermissionRepository | overrides et délégations bornées; permissions des routes constructeur restent des rôles fixes pour modules personnalisés |
| Workflow d'admission/secrétariat | PARTIAL / NOT_TESTED | routes/secretariat.py; SQLiteSecretariatWorkflowRepository; SecretariatWorkflowPage.tsx | affectation et statuts codés; Workflow Builder tenant non identifié |
| Dashboard | PARTIAL / NOT_TESTED | routes/dashboard.py; GetDirectionDashboard; DashboardPage.tsx | dashboard direction avec métriques définies; Dashboard Builder et vues persistées non identifiés |
| Bulletins | PARTIAL / NOT_TESTED | routes/report_cards.py; PrepareReportCard/PublishReportCard; ReportCard entity | snapshot/version et flux préparer/publier/corriger; Document Template Builder non identifié |
| Notifications | PARTIAL / NOT_TESTED | services Brevo/Courier/Firebase et notification routes/services | adaptateurs et règles de livraison ne démontrent pas Notification Rules Builder |
| Form Builder métier | NOT_FOUND | recherche ciblée UI/API/schema/registry | custom modules constituent une forme limitée de formulaire de fiche, pas les formulaires du cœur métier |
| Report Builder | NOT_FOUND | recherche ciblée routes, frontend features, docs | rapports spécifiques existent; requêtes arbitraires configurables non identifiées |
| API/webhook configurables par tenant | NOT_FOUND | integrations, settings, routes | intégrations codées/configurées côté application; interface sûre tenant-scoped non identifiée |
| Validation, simulation et compatibilité | DOCUMENTED / NOT_FOUND | ADR et docs R4.2.x expriment des gates; aucun moteur transverse trouvé | pas de pipeline générique prévisualiser/valider/publier détecté |
| Registry de configuration générique | NOT_FOUND | recherche dans src, frontend/src, migrations | des tables par bounded context existent; aucun registry générique prouvé |

## Lecture prudente

Les preuves de tests existants sont des fichiers de test consultés mais non exécutés, notamment tests/unit/intelligence_platform/test_custom_modules.py, tests/integration/test_academic_policies_http.py, tests/unit/infrastructure/repositories/test_sqlite_school_profile_repository.py et tests/unit/infrastructure/persistence/migrations/test_migration_050_school_profile_audit.py. Elles ne prouvent ni succès courant ni usage réel.
