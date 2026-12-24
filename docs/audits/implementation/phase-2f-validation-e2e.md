# EduNova — Phase 2F : validation E2E

**Branche :** `codex/adr-002-003-004-implementation`  
**Base des simulations :** exclusivement `:memory:` ou `tmp_path`; aucune base locale d’utilisateur.  
**Périmètre :** parcours intermodules, intégrité, permissions ciblées, concurrence et régressions frontend/backend.

## Parcours complet simulé

Le test `tests/integration/test_school_cycle_e2e_isolated.py::test_school_cycle_from_student_record_to_next_year_is_tenant_scoped_and_consistent` traverse les API EduNova avec un établissement jetable :

1. Création de l’élève et lien avec un compte élève.
2. Création/activation de l’année, création et activation de la période, inscription de l’élève et vérification de l’affectation active.
3. Attribution d’un enseignant et d’une matière à la classe.
4. Création d’un frais de 100 USD, deux versements de 40 et 60 USD, puis lecture d’un solde nul.
5. Enregistrement et relecture d’une présence.
6. Création d’un dossier académique, création d’une évaluation par l’enseignant, saisie d’une note, soumission, validation par la direction et consolidation.
7. Validation du dossier, clôture de la période et de l’année, préparation puis validation de la délibération, création et publication du bulletin.
8. Création/activation de l’année suivante et promotion depuis une décision annuelle validée.
9. Rejeu de la promotion : même affectation cible renvoyée, pas de doublon; affectation source fermée, inscription source conservée, portail élève pouvant consulter son bulletin.

Le scénario commence à la création d’un élève, pas à une candidature : aucun module de candidature distinct n’existe dans le dépôt. La décision annuelle est saisie par l’administration dans la simulation; le moteur ne prétend pas déduire une décision annuelle des seules notes.

La simulation a révélé deux défauts bloquants pour la traversée : le repository élèves utilisé par la route des notes n’était pas rattaché au conteneur fourni à `create_app`, et la promotion ne fermait pas l’affectation source. Les dépendances de l’application sont maintenant reliées au conteneur injecté; la fermeture source est transactionnelle et le rejeu audité reste idempotent. Les deux corrections n’ajoutent pas de migration.

## Résultat des scénarios obligatoires

| Scénario | État | Preuves / limite |
|---|---|---|
| A — Parcours normal | **PARTIAL** | Le test E2E traverse élève existant/créé → inscription → frais/paiements → présence → note → consolidation → bulletin → décision annuelle → promotion. L’étape candidature manque parce qu’aucun workflow de candidature n’existe. |
| B — Paiement partiel | **PASS ciblé** | Le test E2E paie 40 puis 60 USD; lots Billing couvrent paiements partiels, reçus, soldes et arriérés. |
| C — Double paiement technique | **PASS ciblé** | `test_billing_advanced_http.py` couvre la même clé idempotente (rejeu) et une même clé avec données différentes (conflit); le scénario E2E couvre deux versements distincts. |
| D — Changement de classe | **PARTIAL** | Les tests dépôt/API couvrent transfert atomique et historique; le E2E n’inspecte pas les notes/présences avant et après une mutation de classe en cours de période. La règle d’affectation des anciens résultats reste à confirmer. |
| E — Redoublement | **PARTIAL** | Une décision annuelle autre que `ADMITTED` ne peut pas déclencher une promotion. Le système n’a pas de commande de redoublement ni de simulation complète d’une réinscription dans la classe choisie. |
| F — Transfert externe | **PARTIAL** | Fermeture et provenance sont couvertes dans des tests de composant/intégration; import dans l’établissement destination et transfert intertenant complet non démontrés. |
| G — Échec de lot de promotion | **FAIL / non disponible comme lot** | Aucune API de promotion en lot. Rollback atomique par élève prouvé; reprise d’un traitement de liste n’existe pas. |
| H — Isolation multi-tenant | **PASS pour les frontières testées** | Tests ciblés des inscriptions, paiements, portails et données académiques vérifient le refus d’identifiants d’un autre tenant. Cela ne couvre pas tous les endpoints du produit. |
| I — Modification après validation | **PARTIAL** | Les corrections de note exigent version/motif et audit; un dossier validé bloque la correction directe. Les procédures globales de reconsolidation, nouvelle délibération et republication ne sont pas entièrement orchestrées par un seul parcours. |
| J — Année clôturée | **PARTIAL** | L’E2E clôture périodes puis année avant décision/promotion. La réouverture est refusée; certains use cases de correction post-clôture n’ont pas encore une règle commune explicite. |

## Contrôles effectués

- **Transactions :** inscription et affectation initiales; transfert; paiement; consolidation; promotion et fermeture de l’affectation source. Les tests ciblés vérifient les rollbacks d’échec.
- **Idempotence :** paiement avec clé; promotion par audit annuel; délibérations persistées. Le E2E rejoue une promotion réussie.
- **Données :** données synthétiques; aucun import/migration sur une base existante.
- **Frontend :** `EnrollmentsPage.test.tsx` — **23 réussis**. Il s’agit des tests de l’écran touché en 2B; cela ne constitue pas un parcours navigateur complet.
- **Intégrations :** paiements externes et notifications restent simulés/non branchés selon la Phase 2C; aucune transaction Flutterwave réelle n’a été envoyée.
- **Permissions :** rôles route/API couverts par les tests ciblés; couverture non exhaustive de tous les modules.

## État des critères de validation de la Phase 2

| Domaine | État | Justification synthétique |
|---|---|---|
| Admission | **FAIL** | Pas de candidature, pièces ou décision d’acceptation distincte. L’inscription opérationnelle existe. |
| Inscription | **PASS ciblé** | Enregistrement annuel tenant-scopé; création avec affectation atomique; historique conservé. |
| Affectation | **PASS ciblé** | Activation exige inscription correspondante; promotion ferme l’affectation source et conserve l’historique. Capacité/niveau non contrôlés. |
| Finance | **PARTIAL** | Encaissement cash, paiements partiels/idempotents, soldes et reçu couverts; fournisseurs externes, remboursement réel et rapprochement non opérationnels. |
| Présences | **PARTIAL** | Appel journalier et corrections versionnées couverts; modèle par séance/matière et parcours de notification non démontrés. |
| Notes | **PARTIAL** | Soumission, publication, calcul central et correction versionnée couverts; politiques legacy et certaines règles établissement restent à cadrer. |
| Bulletins | **PARTIAL** | Snapshot, identité, publication, accès élève et PDF couverts; ventilation détaillée notes/examens indisponible dans les données consolidées. |
| Délibération | **PARTIAL** | Délibération de période calculée sur un snapshot; décision annuelle humaine avec motif, validation et versions. Les règles par cycle restent à valider. |
| Promotion | **PASS individuel ciblé** | Nouvelle inscription/affectation, fermeture de l’affectation source, audit, idempotence et rollback prouvés. Pas de lot. |
| Redoublement | **FAIL** | Pas de parcours dédié; aucune décision métier inventée. |
| Transfert | **PARTIAL** | Transferts internes/externes avec provenance dans le tenant testés; orchestration multiétablissement et continuité importées non prouvées. |
| Multi-tenant | **PASS ciblé** | Filtrage et refus testés sur endpoints sélectionnés; audit de tous les endpoints non réalisé. |
| Sécurité | **PARTIAL** | Autorisations backend et plusieurs cas IDOR/tenant testés; revue exhaustive de tous les rôles/routes non réalisée. |
| Transactions | **PASS ciblé** | Échecs d’insertion, concurrence/idempotence et parcours E2E vérifiés sur opérations clés. Pas de preuve exhaustive sur tout le produit. |
| Tests | **PARTIAL** | Suites ciblées et E2E synthétique réussies; aucun E2E navigateur complet ni environnement de production/prestataire réel. |

## Exécution finale

Le lot backend regroupant le parcours E2E, inscriptions/années, concurrence d’affectations, paiements, bulletins, notes, délibérations, promotion et isolation est terminé : **170 tests réussis, 4 avertissements, aucun échec en 420,57 secondes**. Le premier passage avait échoué sur l’ancienne attente que l’affectation source reste active après promotion. Le contrat a été vérifié et corrigé : l’affectation source est fermée dans la transaction de promotion; le test correspondant a été mis à jour, puis le lot complet a été relancé avec succès.

Les quatre avertissements viennent de la dépréciation de `opentelemetry._logs`, de l’usage de `httpx` avec `starlette.testclient` et de deux avertissements fpdf concernant le format A5. Ils ne correspondent pas à des échecs des scénarios.

## Décisions qui bloquent l’achèvement métier

- Workflow de candidature et conditions entre acceptation et inscription.
- Décisions annuelles/critères par cycle, décision conditionnelle, redoublement, équivalence/capacité et autorité du conseil.
- Corrections d’une année clôturée, effets d’un transfert sur les notes et présences déjà enregistrées.
- Paiements externes, remboursements, rapprochement financier et notifications effectivement délivrées.
- Présence par journée ou par séance; détails d’évaluation à afficher sur les bulletins.

**PHASE 2F — VALIDATION PARTIELLE; lot backend final vert (170 réussis, 0 échec)**  
**MIGRATION : AUCUNE**  
**BASES UTILISATEUR : INTACTES**  
**COMMIT / PUSH : AUCUN**
