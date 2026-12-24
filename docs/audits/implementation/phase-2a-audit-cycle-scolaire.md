# EduNova — Phase 2A : audit du cycle scolaire

**Dépôt :** `E:\EduNova-adr-implementation`  
**Branche examinée :** `codex/adr-002-003-004-implementation`  
**HEAD de référence :** `23baf6e`  
**Périmètre :** admission, inscriptions, affectations, frais, paiements, présences, évaluations, consolidation, bulletins, décisions annuelles, promotion, transfert et clôture.

## 1. Conclusion CTO

EduNova possède des fondations métier sérieuses : plusieurs écritures sont transactionnelles, les données sont largement filtrées par établissement, les paiements ont une clé d’idempotence, et les évaluations, bulletins et promotions utilisent des versions ou une piste d’audit. Les tests ciblés exécutés ici passent.

Le cycle complet n’est toutefois pas démontré pour une école. Le premier maillon demandé — la candidature, avec pièces et décision d’admission — n’existe pas comme parcours métier : le code crée directement une inscription active et une affectation active. L’affectation peut aussi être créée et activée séparément d’une inscription. Le redoublement n’a pas de parcours explicite, il n’existe pas d’opération de promotion par lot, et les changements après clôture ne sont pas uniformément bloqués. Les portails parent et élève affichent des données financières et scolaires, mais le parent n’a pas de paiement en ligne branché au moteur de caisse.

**Verdict :** EduNova peut soutenir des opérations scolaires courantes dans un établissement pilote, avec procédures manuelles et contrôle de la direction. Les preuves examinées ne suffisent pas à le qualifier d’ERP scolaire autonome pour toutes les étapes d’une école, ni à promettre un cycle annuel sans rapprochement manuel. Les décisions annuelles doivent rester humaines; aucun seuil national ou congolais n’est supposé dans ce rapport.

## 2. Méthode et preuves

L’audit a suivi les use cases, entités, repositories, routes API, migrations, pages frontend et tests pertinents. Une route ou un écran a été considéré comme une preuve de disponibilité d’interface, jamais à lui seul comme preuve de cohérence métier.

Deux lots de tests existants ont été exécutés sur les environnements isolés déclarés par les tests (`:memory:` ou `tmp_path`) :

- `tests/integration/test_sqlite_enrollment_repository.py`, `test_annual_reviews_http.py`, `test_report_cards_http.py`, `test_billing_advanced_http.py`, `test_deliberation_http_semantics.py`, `tests/isolated/test_student_promotion_http_isolated.py` et `test_attendance_http_isolated.py` : **42 réussis**.
- `tests/integration/test_fifty_decisions_lifecycles_http.py`, `test_hr_enrollment_tenant_isolation_http.py`, `test_attendance_bulk_http.py`, `test_assessments_http.py` et `test_permissions_repository.py` : **37 réussis**.

**Résultat cumulé : 79 réussis.** Deux avertissements de dépréciation proviennent de FastAPI/Starlette et OpenTelemetry. Aucun test n’a été ajouté. Les tests n’ont pas formé un seul scénario E2E couvrant l’ensemble des modules. Le premier essai avec le Python système s’est arrêté au chargement faute de `psycopg_pool`; le virtualenv d’audit présent dans le dépôt a ensuite exécuté les tests. Aucune base utilisateur ni migration n’a été utilisée.

## 3. Architecture et parcours réellement disponible

Le domaine académique est séparé en entités, use cases, interfaces de repositories et adaptateurs SQLite. Les routes FastAPI reçoivent le tenant depuis le contexte authentifié. Les sous-domaines importants sont `academic`, `billing`, `identity`, `tenancy`, `integrations` et `school_documents`.

Le parcours observé est le suivant :

1. L’administration crée ou importe un dossier élève (`students.py`, `CreateStudent`, import avec aperçu/commit).
2. Un membre ADMIN ou DIRECTION crée une inscription pour une année active. `EnrollStudent` vérifie l’élève, l’année, la classe et l’option, puis le repository écrit inscription et affectation active dans une transaction.
3. Les frais sont créés puis affectés explicitement à un élève ou aux affectations actives d’une classe et d’une année. L’affectation de frais crée les créances correspondantes.
4. Un rôle finance autorisé enregistre un paiement en espèces, produit un reçu et met à jour la créance dans une transaction. Une correction financière se fait par contre-écriture.
5. Le secrétariat ne figure pas dans les rôles autorisés sur les routes d’inscription et de présence auditées. Pour la présence, ADMIN/DIRECTION et enseignants affectés peuvent lire ou pointer; les enseignants doivent avoir l’affectation correspondante.
6. Les enseignants créent les évaluations sur une période active, saisissent les notes, puis les soumettent. ADMIN/DIRECTION publie ou demande une correction. Le carnet de notes publié est consolidé vers le dossier académique.
7. Une délibération de période validée et un dossier académique validé permettent de préparer puis publier un bulletin versionné. Les bulletins publiés sont accessibles à l’élève lié et au parent lié.
8. En fin d’année, les périodes doivent être clôturées, le dossier de chaque période doit être validé, puis la direction prépare et valide une décision annuelle motivée. Seule une décision annuelle validée `ADMITTED` permet à l’opération individuelle de promotion de créer l’inscription et l’affectation de l’année cible.
9. Un transfert interne ferme l’ancienne inscription et affectation et crée les suivantes dans une transaction. Un transfert externe ferme la paire active et conserve le nom de destination dans les données de provenance.

Le parcours est donc **un parcours d’inscription directe**, pas un processus de candidature puis admission.

## 4. Inventaire des profils métier

| Profil | Peut faire réellement (preuves API/domain) | Devrait faire dans le cycle | État et complexité observés | Manques principaux |
|---|---|---|---|---|
| Administrateur | Gérer élèves/imports, inscriptions, affectations, années, structure, évaluations, finance, décisions et bulletins selon les routes et rôles. | Administrer l’établissement sans cumuler inutilement validation pédagogique et encaissement quotidien. | Couverture large; beaucoup d’opérations restent réparties entre plusieurs écrans/endpoints. | Candidature; parcours guidé; vue complète des préconditions avant clôture/promotion. |
| Direction | Inscription/transfert, supervision pédagogique, publication, finance de gestion, clôture et décision annuelle. | Arbitrer les cas d’exception et approuver les étapes sensibles. | Les validations existent, mais les processus d’exception et le redoublement ne forment pas un parcours explicite. | Délibération annuelle configurable et lot de promotion/reprise. |
| Secrétariat | Gestion de dossiers et import selon certains écrans; les routes d’inscription et présence examinées n’acceptent explicitement que ADMIN/DIRECTION pour ces opérations. | Déposer/compléter un dossier, inscrire, changer de classe, pointer selon délégation. | Rupture entre rôle métier attendu et rôles explicitement autorisés sur des routes clés. | Permissions fines et opérationnelles pour le secrétariat, sans lui donner les privilèges finance/direction. |
| Enseignant | Évaluations et notes des classes/matières auxquelles il est affecté; roster et présence de classe affectée. | Saisir notes/absences, expliquer une correction, suivre les dossiers à compléter. | Contrôle d’affectation serveur présent; présence collective et évaluation ont des parcours distincts. | Une séance de présence explicite, motifs textuels d’absence, rapprochement lors d’un changement de classe. |
| Comptable | Consultation finance, encaissement, correction financière selon les rôles finance. | Suivre créances, clôtures, rapprochements, états/export et corrections autorisées. | Paiement cash et contre-écriture présents; l’intégration à une comptabilité générale n’est pas démontrée ici. | Exports/rapprochement comptable E2E et règles de clôture/retour validées. |
| Caissier | Peut enregistrer un paiement via le rôle finance; ne figure pas dans `FINANCE_ENTRY_ROLES`, qui protège la création/clôture de frais et la correction. | Encaisser, retrouver le solde, émettre/réimprimer un reçu. | Séparation utile entre encaissement et gestion; actions de relance ne prouvent pas un envoi. | Encaissement mobile money réel et interface quotidienne testée avec caisse et reçu. |
| Parent | Portail lié : enfants, bulletins publiés, résumé financier. Les liens parent-enfant sont vérifiés côté serveur. | Voir obligations, échéances, paiements et notifications; payer selon les moyens de l’école. | Lecture contrôlée disponible; le résumé est en lecture seule. | Paiement/confirmation en ligne non connecté au moteur Billing audité; notifications de relance non démontrées. |
| Élève | Profil, périodes et bulletins officiels via lien élève et inscription active. | Consulter sa classe, son travail, présences et résultats publiés. | Accès bulletin borné au profil lié; état d’inscription active requis sur l’authentification. | Couverture réelle des autres vues pédagogiques et tests E2E du portail à confirmer. |

## 5. Matrice synthétique des capacités

`Oui` signifie qu’un chemin serveur a été trouvé et qu’au moins un test pertinent existe; cela ne signifie pas que tous les parcours de production sont validés.

| Opération | Admin | Direction | Secrétariat | Enseignant | Comptable | Caissier | Parent | Élève |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Créer/importer un dossier élève | Oui | Partiel | Partiel | Non | Non | Non | Non | Non |
| Inscrire / transférer | Oui | Oui | Non sur les routes auditées | Non | Non | Non | Non | Non |
| Affecter / changer la classe | Oui | Oui | Non sur les routes auditées | Non | Non | Non | Non | Non |
| Pointer une présence | Oui | Oui | Non sur route individuelle/bulk auditée | Oui, affectation active | Non | Non | Lecture partielle portail | Lecture à confirmer |
| Créer/saisir notes | Oui | Oui | Non | Oui, affectation active | Non | Non | Résultats publiés | Résultats publiés |
| Publier résultats/bulletins | Oui | Oui | Non | Soumission seulement | Non | Non | Lecture bulletin publié | Lecture bulletin publié |
| Consulter situation financière | Oui | Oui | Non confirmé | Non | Oui | Oui | Oui, lecture | Non confirmé |
| Encaisser paiement cash | Oui | Oui | Non confirmé | Non | Oui | Oui | Non | Non |
| Corriger/annuler paiement | Oui | Oui | Selon route de correction, rôles finance d’entrée | Non | Oui | Non | Non | Non |
| Décision annuelle / promotion | Oui | Oui | Non | Non | Non | Non | Non | Non |

## 6. Anomalies et risques prioritaires

| ID | Gravité | Module / constat actuel | Preuve vérifiable | Impact et recommandation | Dépendances |
|---|---|---|---|---|---|
| CYC-01 | Élevée | Pas de candidature distincte. `EnrollStudent` produit directement une inscription active et une affectation active. | `src/academic/application/use_cases/enroll_student.py` (`EnrollStudent.execute`); `src/presentation/api/routes/enrollments.py`; recherche du modèle/route candidat sans résultat métier. | Impossible de suivre pièces, soumission, décision, liste d’attente ou admission conditionnelle. Concevoir le flux après validation des statuts, pièces et conditions par l’école. | Élèves, responsables, documents, finance, portail. |
| CYC-02 | Élevée | Une affectation peut être créée seule en brouillon puis activée sans preuve d’une inscription active correspondante. | `create_student_assignment.py` vérifie élève/classe/année mais ne lit pas Enrollment; `ChangeStudentAssignmentStatus.activate` vérifie année/classe/unicité mais pas inscription. | Deux sources de vérité peuvent diverger et alimenter présence/frais/promotion différemment. Aligner les invariants dans un use case commun ou imposer le lien transactionnel. | Inscriptions, présence, frais, notes, promotion. |
| CYC-03 | Élevée | Les opérations de changement sur une inscription ne contrôlent pas uniformément le statut de l’année; la correction de présence ne consulte pas période/année avant correction. | `TransferEnrollment` et `ChangeEnrollmentStatus` dans `enroll_student.py`; `CorrectAttendance.execute`; le contrôle de date/année est présent à la saisie, pas à la correction. | Une année déclarée close peut encore subir certains transferts, retraits ou corrections. Définir une procédure de révision autorisée et bloquer le reste. | Historique, bulletin, décision annuelle, audit. |
| CYC-04 | Moyenne | Pas de parcours explicite de redoublement. La décision annuelle `FAILED` existe, mais `ApplyStudentPromotion` n’accepte que `ADMITTED`; aucune commande dédiée au redoublement n’a été trouvée. | `deliberation.py` (`DeliberationDecision`); `apply_student_promotion.py`; `annual_reviews.py`. | Les agents doivent reconstruire manuellement la réinscription d’un redoublant; risque de passer outre la décision. Définir la portée et créer un parcours séparé après décision métier. | Décision annuelle, inscription, classe, finance. |
| CYC-05 | Élevée | Aucune promotion par lot n’a été trouvée. La promotion individuelle est atomique et journalisée. | `ApplyStudentPromotion.execute`; `SQLiteEnrollmentRepository.promote_with_assignment_atomically`; route `/student-assignments/promote`; migration 091 d’audit annuel. | La fin d’année nécessite des opérations répétées; échec au milieu d’une liste demande reprise manuelle. Ajouter une commande reprenable, par élève, avec rapport d’erreurs et idempotence. | Inscriptions, affectations, audit, portail. |
| CYC-06 | Moyenne | Limite de classe/capacité absente du modèle visible; classe porte nom/tenant/active seulement. | `src/academic/domain/entities/academic_class.py`; validation d’inscription/transfert dans `enroll_student.py`. | L’application n’empêche pas un dépassement de capacité; décider si l’école utilise une limite et si elle autorise les dérogations. | Configuration établissement, inscription, promotion. |
| CYC-07 | Élevée | Intégration de paiement non opérationnelle dans le flux financier scolaire audité : Billing n’accepte que `CASH`; le parent voit son solde en lecture. Le gateway Flutterwave contient une vérification webhook explicitement mockée. | `sqlite_repository.py` (`record_payment`, refus si mode != CASH); `parent_portal.py` résumé financier; `flutterwave_payment_gateway.py` `verify_webhook` TODO/mock. | Ne pas annoncer Flutterwave/mobile money comme paiement actif. Avant branchement, vérifier signature, idempotence, rapprochement, retours réseau et réconciliation tenant. | Finance, portails, secrets, worker/outbox, comptabilité. |
| CYC-08 | Moyenne | La relance d’arriéré enregistre canal/destinataire/notes, mais le use case appelle un repository d’enregistrement; aucun fournisseur n’est appelé depuis ce parcours. | `BillingService.record_arrear_reminder`; `sqlite_repository.py` (`record_arrear_reminder`); tests `test_billing_arrears_reminders_http.py`. | L’interface doit distinguer « relance enregistrée » de « message envoyé ». Connecter un fournisseur ou renommer l’action en suivi manuel. | Communications, préférences et consentement, finance. |
| CYC-09 | Moyenne | Présence sans entité séance; clé opérationnelle est élève/classe/période/date. | `Attendance`; `SQLiteAttendanceRepository.record_many`; `RecordClassAttendance`. | Ne couvre pas clairement plusieurs séances ou matières le même jour; règle à confirmer avant toute évolution. Les doubles entrées actuelles sont rejetées, ce qui est utile pour un appel journalier. | Emploi du temps, enseignants, statistiques, portail parent. |
| CYC-10 | Moyenne | Le carnet de notes utilise des valeurs par défaut legacy si aucune politique n’est configurée (barème 20, seuil 10, seuil matière 8, deux matières échouées). | `src/presentation/api/routes/assessments.py` (`policy_snapshot` de création d’évaluation). | Le résultat peut ne pas correspondre au système éducatif ou aux règles de l’école si l’absence de configuration passe inaperçue. Afficher clairement l’origine de la règle et exiger une confirmation/configuration par établissement. | Politiques académiques, consolidation, délibération, bulletin. |
| CYC-11 | Moyenne | Consolidation, préparation de bulletin et validation annuelle sont des étapes manuelles séparées; aucune orchestration globale du cycle ni notification fiable n’est démontrée. | route `/assessments/gradebook/consolidate`; use cases `PrepareReportCard`, `PublishReportCard`, `ManageAnnualReviews`; tests de composants séparés. | Risque d’oubli et de dossier incomplet malgré des modules individuellement fonctionnels. Fournir une checklist de fin de période/année et des états d’avancement. | Tous modules du cycle, portail, notifications. |
| CYC-12 | Moyenne | Permissions métier non uniformes pour le secrétariat : routes d’inscription/affectation et présence individuelle/bulk acceptent ADMIN/DIRECTION, pas SECRETARIAT. | Dépendances `require_role` dans `enrollments.py`, `student_assignments.py`, `attendance.py`. | Un établissement peut devoir attribuer des privilèges de direction ou contourner le parcours quotidien. Définir une matrice d’accès claire, testée au backend. | RBAC, onboarding tenant, UX. |
| CYC-13 | Faible à moyenne | Le bilan de ces tests ne prouve pas un parcours E2E depuis l’interface et aucun scénario unique ne traverse tous les modules. | Les 79 tests exécutés sont tests repository/API/use case isolés; les pages ont leurs tests frontend distincts. | Une école peut rencontrer des incohérences entre formulaires, contrats API et écrans malgré les bons tests de composants. Ajouter E2E isolés avant de conclure à une mise en service complète. | Frontend, API, configuration de tests, CI. |

## 7. Transactions, isolation, audit et intégrations

### Garanties démontrées

- Le tenant est injecté côté serveur depuis l’identité active; les routes auditées ne prennent pas un `tenant_id` libre du corps métier.
- Les repositories enrollment, billing et attendance emploient des transactions explicites pour les opérations composites. Les tests couvrent des rollbacks d’inscription/transfert/promotion et des doublons.
- Paiements : clé d’idempotence par tenant, montant restant contrôlé, devise vérifiée, reçu créé avec paiement, frais mis à jour en transaction; contre-écriture plutôt que suppression du paiement.
- Notes : évaluations soumises/publiées/clôturées avec contrôles de version; correction publiée par direction/admin et blocage lorsque le dossier académique est déjà validé. Les notes ont une piste d’audit.
- Bulletin : snapshot/hachage des données source, versions de dossier/délibération et correction comme nouvelle version.
- Décision annuelle : motif requis, sources de période/version capturées et revérifiées à la validation; promotion garde une provenance auditée et transactionnelle.
- Parent : accès au bulletin et au résumé financier après vérification du lien de responsabilité avec l’enfant.

### Limites à traiter

- La clé d’idempotence protège l’écriture d’un paiement répété, mais les flux d’un fournisseur externe n’aboutissent pas à Billing dans le code observé.
- L’outbox existe (migrations 070/091 et dispatcher), mais sa présence n’est pas la preuve que chaque opération du cycle publie un événement ni qu’un fournisseur externe l’a délivré.
- Certaines décisions annuelles sont un enregistrement humain motivé après fermeture de l’année; l’algorithme ne déduit pas la décision. Cette séparation est saine mais les règles de conseil, dérogations et catégories doivent être confirmées.
- Les migrations testées sont historiques; aucune migration n’a été exécutée sur une base existante pendant cet audit.

## 8. Règles : portée et questions ouvertes

| Portée proposée par les preuves | Exemples déjà observés | À confirmer avant d’étendre |
|---|---|---|
| Globale, invariant technique | Tenant authentifié, unicité active, validation de devise, transitions de statut, audit de correction, snapshots de version. | Règles de conservation et autorité de réouverture. |
| Établissement/tenant | Élèves, classes, matières, années et périodes; profils et logo; politiques académiques lorsqu’elles sont configurées; frais propres au tenant. | Capacité de classe, pièces d’admission, frais obligatoires/optionnels, pénalités, circuit de validation et permissions secrétariat. |
| Année/période | Inscription liée à l’année; période liée à année; note et présence datées; clôture des périodes puis de l’année; frais affectés par période. | Changement de classe au milieu d’une période, effets sur les bulletins/notes et paiements restant dus après sortie. |
| Niveau/classe/option | Affectation et options; politiques académiques peuvent avoir une portée class/année. | Progression autorisée, équivalence de niveau, capacité, option par classe et critères de promotion. |
| Décision humaine | Admission n’existe pas; la décision annuelle est saisie avec motif puis validée par un utilisateur ADMIN/DIRECTION. | Conditions d’admission, cas conditionnels, autorité du conseil, barèmes nationaux ou propres à l’école, redoublement, diplomation et exception. |

Questions métier à garder ouvertes :

1. Quels statuts et pièces sont obligatoires pour une candidature, et qui peut accepter/refuser ?
2. Une classe a-t-elle une capacité maximale, et qui peut autoriser un dépassement ?
3. Un changement de classe prend-il effet sur les notes/présences antérieures ou seulement à partir d’une date ?
4. Le redoublement doit-il créer la nouvelle inscription dans la même classe automatiquement, ou laisser la classe au choix de la direction ?
5. Quels critères déterminent la décision annuelle par cycle/niveau, et quelles décisions restent exclusivement au conseil ?
6. Une année clôturée est-elle totalement immuable, ou une révision formelle autorisée permet-elle certaines corrections ?
7. Quelles méthodes de paiement (espèces, mobile money, banque) sont actives au lancement et quel circuit de rapprochement exige l’école ?
8. La présence représente-t-elle un appel journalier ou une séance par matière/cours ?

## 9. Scénarios de simulation A–J

Les tests cités ci-dessous utilisent des bases jetables. « Partiel » signifie que des étapes sont couvertes individuellement, pas que l’intégralité du scénario a été exécutée en une session E2E.

| Scénario | Préconditions, acteurs et données | Opérations / attendu | Résultat courant, erreurs et invariants | Tests existants pertinents |
|---|---|---|---|---|
| **A — Parcours normal** | Tenant A, élève sans inscription, année active, classe/options, frais, période, enseignant affecté; secrétariat, comptable/caissier, enseignant, direction, élève/parent. | Candidature → décision → inscription → classe → frais → versement → reçu → présence → notes → consolidation → bulletin → décision annuelle → promotion. | **Échec comme parcours complet** dès la candidature : pas d’aggregate/route candidature. Les étapes à partir d’inscription existent mais ne sont pas testées ensemble. Inscription/affectation et promotion individuelle sont atomiques; source validée requise pour bulletin/promotion. | `test_admission_and_active_assignment_are_created_atomically...`, `test_annual_review_can_be_prepared_validated_and_used_for_promotion`, tests billing/attendance/assessment/report-card séparés. |
| **B — Paiement partiel** | Frais de 100 USD pour un élève du tenant; caisse/finance. | Encaisser 40 puis vérifier reçu et reste 60; encaisser le reste. | **PASS ciblé.** Paiements partiels/multiples, solde, reçu et arriéré testés; mauvaise devise et dépassement rejetés. Mode non espèces refusé. | `test_partial_payment_leaves_correct_arrear`, `test_multiple_payments_on_same_charge`, `test_payment_exceeding_balance_rejected`. |
| **C — Double soumission** | Même tenant/frais, deux requêtes avec clé identique; puis même clé avec montant différent. | Répéter l’appel réseau. | **PASS ciblé.** Même opération idempotente, clé réutilisée pour autre montant en conflit, pas de second encaissement. Concurrence fournisseur externe non démontrée. | `test_payment_idempotency_same_key_same_data`, `test_payment_idempotency_conflict_different_amount`. |
| **D — Changement de classe** | Inscription/affectation active, nouvelle classe active et options compatibles; direction. | Transférer en interne, inspecter ancien/nouveau dossiers, présences, notes et historiques. | **PARTIEL.** Ancienne et nouvelle inscription/affectation sont conservées atomiquement; conflits incohérents refusés. Les tests ne démontrent pas le traitement des notes/présences de la période après changement. | `test_enrollment_creation_class_transfer_and_provenance`, rollback de transfert dans `test_sqlite_enrollment_repository.py`. |
| **E — Redoublement** | Année source fermée, dossier annuel complet, décision `FAILED`; direction. | Appliquer la décision de répétition puis réinscrire dans l’année cible. | **PARTIEL/FAIL parcours.** Promotion refuse toute décision autre que `ADMITTED`, protégeant contre une promotion fautive; aucune commande dédiée au redoublement n’est trouvée. Un chemin manuel peut contourner l’intention métier si l’année cible est active. | `test_promotion_rejects_a_non_admission_annual_decision`; pas de test de workflow de répétition identifié. |
| **F — Transfert externe** | Inscription et affectation actives et cohérentes; destination externe; direction. | Fermer l’inscription et l’affectation, garder motif/destination, tenter lecture depuis un autre tenant. | **PARTIEL.** Fermeture en transaction et conflits de tenant testés. Pas de dossier reçu/importé dans le tenant destination, ni transfert inter-tenant. | `test_withdrawal_and_graduation_close_operational_assignment_atomically`, `test_enrollment_mutations_cannot_close_or_transfer_another_tenants_record`. |
| **G — Échec en lot de promotion** | Plusieurs élèves avec décision admise; un dossier cible conflictuel/erreur en cours. | Exécuter lot, provoquer erreur, reprendre. | **FAIL/non disponible comme lot.** La promotion d’un élève est transactionnelle et auditée; aucun endpoint/service de lot trouvé. Le rollback par élève est prouvé, mais le comportement d’une liste n’existe pas. | `test_promotion_rolls_back_target_enrollment_when_assignment_insert_fails`; aucune API batch trouvée. |
| **H — Isolation tenant** | Utilisateur tenant A, identifiants d’élève/inscription/charge/bulletin du tenant B. | Lire et muter avec l’ID B. | **PASS pour les cas testés.** Routes/repositories filtrent par tenant et mutations refusent les objets étrangers. Cela ne démontre pas tous les endpoints de tous les modules. | `test_sqlite_enrollment_rejects_cross_tenant_foreign_key`, `test_enrollment_mutations_cannot_close_or_transfer_another_tenants_record`, cas cross-tenant Billing du fichier `test_billing_http.py`. |
| **I — Modification après validation** | Note publiée ou présence enregistrée; dossier académique et bulletin versionnés. | Corriger avec motif/version, vérifier audit/reconsolidation et bulletin remplacé. | **PARTIEL à PASS sur contrôles ciblés.** Note publiée modifiable seulement par admin/direction; dossier validé bloque correction et demande révision/reconsolidation. Présence utilise une version attendue. Le cycle jusqu’à republication de bulletin n’est pas simulé de bout en bout. | `test_post_publication_correction_is_admin_only_versioned_and_blocks_validated_record`, `test_correction_uses_expected_version_and_authenticated_tenant`, tests report card correction/version. |
| **J — Modification d’année clôturée** | Affectation, présence, note et décision liées à une année fermée; utilisateurs admin/enseignant. | Modifier chaque type d’objet. | **PARTIEL/risque.** Création d’inscription refuse année non active; la décision annuelle exige année close. Correction de présence ne vérifie pas l’état année/période et la correction de note s’appuie sur état évaluation/dossier plutôt que sur fermeture de l’année. Il n’existe pas de procédure unique de réouverture. | `test_annual_review_requires_complete_closed_year`; pas de scénario complet de refus pour tous les objets après clôture identifié. |

## 10. Notation initiale (sur 100)

Notes d’audit du dépôt, pas une note de mise en production. Les tests réussis donnent crédit aux comportements effectivement testés; l’absence d’E2E, d’intégration réelle ou de règle configurée réduit la note. Une route sans preuve de bout en bout n’est pas comptée comme capacité complète.

| Critère | Note | Points positifs et défauts qui justifient la note | Amélioration nécessaire |
|---|---:|---|---|
| Complétude du cycle | 48 | Inscription à promotion individuelle existent; candidature et redoublement absents, pas de promotion en lot. | Compléter les vrais parcours d’admission, répétition, sortie et batch. |
| Cohérence métier | 58 | Contrôles de versions, sources validées, transferts atomiques; affectation activable sans inscription et année close gérée inégalement. | Unifier invariants, clarifier dates d’effet et révision. |
| Fiabilité financière | 76 | Espèces, paiements partiels, reçus, idempotence et contre-écriture couverts; aucun connecteur externe confirmé dans Billing. | E2E caisse/rapprochement; brancher un fournisseur seulement après sécurité et tests. |
| Fiabilité pédagogique | 68 | Workflow évaluation, consolidation, dossier, délibération de période et bulletin versionné; valeurs legacy et transfert de classe non suivis jusqu’au bulletin. | Politiques configurées/visibles et simulation de cycle complet. |
| Gestion des données | 74 | Scopes tenant, versions, provenance de promotion/transfert et historiques; divergence affectation/inscription possible. | Contraintes d’intégrité inter-agrégats et règles de conservation. |
| Interopérabilité | 49 | Outbox versionnée et intégrations dédiées existent; appels réels du cycle et déclencheurs de paiement/notifications non prouvés. | Contrats, consommateurs, retries, idempotence externe et tests de livraison. |
| Sécurité | 79 | Tenant authentifié, rôles, liens parent/enfant, audit, tests anti-cross-tenant; couverture endpoint par endpoint incomplète et différences de rôle secrétariat. | Matrice RBAC et tests IDOR exhaustifs sur cycle. |
| Expérience utilisateur | 55 | Pages dédiées et services présents; pas de navigation réelle de l’utilisateur ni E2E mobile dans ce lot. | Test utilisateur, parcours guidé et erreurs/action accessible. |
| Automatisation | 42 | Paiement idempotent, frais affectables par classe, outbox, import avec aperçu; relances notées manuellement et pas de batch de promotion. | Orchestration avec reprise sûre, sans automatiser les décisions humaines. |
| Couverture des tests | 72 | 79 tests ciblés passés et plusieurs rollbacks/tenants/conflits prouvés; pas d’E2E A complet ni test de production/prestataire réel. | Ajouter E2E isolés et couverture des anomalies de cette cartographie. |

## 11. Priorités et plan des phases suivantes

1. **P0 — Cohérence des inscriptions et affectations (2B).** Unifier création/activation et garantir qu’une affectation active correspond à une inscription active de même tenant, élève, année et classe. Vérifier aussi le comportement sur année clôturée. Conserver les transferts atomiques et ajouter les tests de rollback/idempotence nécessaires.
2. **P0 — Clôture et révision (2B/2D).** Définir un contrôle serveur commun pour les objets d’une année clôturée; ne pas inventer de rôle ou de réouverture. Documenter les points où une procédure exceptionnelle est indispensable.
3. **P1 — Scénario E2E normal et transferts (2F).** Un test synthétique unique doit traverser inscription → frais/paiement → présence → évaluation/consolidation → bulletin → décision annuelle → promotion, plus un parcours changement de classe et transfert externe.
4. **P1 — Finance scolaire (2C).** Rendre visibles limites actuelles : cash seulement dans Billing, parent en lecture seule, Flutterwave non branché et vérification webhook mockée. Définir d’abord moyens de paiement, rapprochement, remboursement et portée des frais. Tester double requête et échec réseau à la frontière fournisseur.
5. **P1 — Accès métier (2B/2D).** Valider les permissions quotidiennes du secrétariat, la séparation caissier/comptable et les portails parent/élève. Ajouter des tests backend, pas seulement masquer des actions UI.
6. **P1 — Pédagogie (2D).** Rendre explicite la politique active ou le profil legacy appliqué; préciser l’unité de présence (appel journalier vs séance); tester correction de note après clôture, reconsolidation et nouveau bulletin.
7. **P2 — Admission et progression (2B/2E).** Après décisions métier, modéliser candidature, pièces, revue/acceptation, conversion en inscription, redoublement et capacité de classe si requise. Ne pas transformer une note en décision automatique.
8. **P2 — Notifications et exploitation (2C/2F).** Distinguer trace de relance d’un envoi, documenter consommateurs outbox, retry, dead-letter et affichage des états de délivrance.
9. **2F — Validation finale.** Exécuter E2E/UI/mobile isolés, règles multi-tenant, concurrence, migrations uniquement sur bases temporaires, analyse des risques résiduels; publier les preuves et les fonctions encore simulées.

### Décisions à confirmer avant les changements correspondants

- Statuts/pièces/approbateurs de candidature; permission de secrétariat.
- Critères annuels par cycle/niveau, décision de redoublement, exceptions et autorité du conseil.
- Capacité de classe, changements en cours de période et effets sur les données déjà produites.
- Politique de réouverture/révision d’une année clôturée.
- Modes de paiement au lancement et exigences de rapprochement/remboursement.
- Signification métier de présence par date ou par séance.

## 12. Périmètre protégé et suite

Ce document termine la cartographie Phase 2A. L’état initial avait des changements non commités de Phase 1; ils ont été conservés. Aucun code fonctionnel, migration ou base existante n’a été modifié pendant la Phase 2A. Aucun commit ni push n’a été exécuté. La Phase 2B peut maintenant commencer dans le cadre de l’instruction de poursuite donnée ensuite par l’utilisateur, en traitant d’abord les invariants qui ne dépendent pas des décisions métier ci-dessus.

**PHASE 2A — TERMINÉE**

**MODIFICATIONS DE CODE : AUCUNE**

**BASES UTILISATEUR : INTACTES**

**MAIN : INTACTE**

**COMMIT / PUSH : AUCUN**
