# Personnalisation financière, RH et administrative

## Finance

Le code définit des opérations de facturation précises : types de frais, affectations, échéances, paiements, correction/annulation, exemptions, devises et rapports. Les routes sont dans src/presentation/api/routes/billing.py; les commandes passent par src/billing/application/service.py et des objets de valeur dédiés. FeeCatalogPanel.tsx est l'écran de catalogue. Les réponses de frais transportent une version; les affectations transportent fee_type_version et snapshot_class_id. Les migrations billing 026–038 couvrent catalogue, affectations et snapshots. Cela montre une configuration métier limitée et structurée, pas un constructeur financier universel.

Les paiements doivent rester des opérations dédiées et compensatoires. Les champs de facture, remises, change et reçus ne doivent pas produire d'écritures via un formulaire générique. La revue n'a pas exécuté de transaction ni vérifié les calculs en base.

## RH et administration

src/presentation/api/routes/hr.py expose profil, contrats, affectations, congés et invitations avec permissions distinctes. src/infrastructure/repositories/sqlite_staff_hr_repository.py est une persistance de domaine. StaffHRPage.tsx et PayrollPanel.tsx présentent des écrans spécialisés. La paie attend une base légale et métier validée; le code ne démontre pas un constructeur de règles salariales libre ni une certification réglementaire.

Workflow de secrétariat : routes/secretariat.py et SQLiteSecretariatWorkflowRepository proposent un flux d'items et statuts avec actions codées. Les paramètres de transition ne sont pas un Workflow Builder démontré.

## Statuts

Finance : PARTIAL / NOT_TESTED. Référentiel frais et politiques opérationnelles codées; preview générale, publication/approbation configurable et migration de politique non prouvées.

RH : PARTIAL / NOT_TESTED. Capacité métier visible, mais modèle de personnalisation et paie locale restent incomplets/non certifiés.

Constructeurs financiers/RH/workflow : NOT_FOUND après recherche ciblée des API, pages, schémas et migrations.

## Garde-fous recommandés

Approver distinct pour publication des frais et paramètres sensibles; devise explicite, arrondi déterministe, périodes d'effet, snapshots des frais affectés et compensation immuable; aucun changement rétroactif aux paiements/reçus. Pour RH, rôles à moindre privilège, séparation dossier/paie, politique locale validée par experts, dates d'effet et preuve d'approbation. Tous les preview sont read-only et refusent les données inter-tenant.
