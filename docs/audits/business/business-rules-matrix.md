# Matrice des règles métier vérifiées

Dépôt : `E:\EduNova-projet`, HEAD `79d27c3`. Chaque règle est vérifiée dans le code réel avec sa localisation et son test (quand il existe).

Légende d'application : DB = contrainte SQL/trigger ; DOM = entité/service de domaine ; APP = use case ; HTTP = dépendance FastAPI.

## Cycle de vie de l'élève

| ID | Règle | Application | Preuve | Test |
|---|---|---|---|---|
| EL-01 | Statuts : ENROLLED, SUSPENDED, GRADUATED, WITHDRAWN ; GRADUATED et WITHDRAWN terminaux | DOM | `src/academic/domain/entities/student.py` (`_TRANSITIONS`) | `tests/unit/domain/entities/test_student.py` |
| EL-02 | Suspension/réactivation/diplomation/retrait réservés ADMIN/DIRECTION | HTTP | `students.py` (`require_role("ADMIN","DIRECTION")`) | `test_fifty_decisions_lifecycles_http.py` |
| EL-03 | Le changement de statut ne peut pas passer par une mise à jour arbitraire des métadonnées | DOM | `test_students_update_http.py::test_student_status_cannot_be_changed_by_metadata_update` | idem |
| EL-04 | Matricule unique par tenant (index partiel) | DB | migration_043 (`uq_students_tenant_registration_number`) | `test_students_http.py` |
| EL-05 | Lien parent-élève : relationship_type contraint, vérification `is_parent_of` avant toute donnée enfant | DB + APP | migration_044, `parent_portal.py` (403 sans lien) | `test_parent_portal_http.py`, `test_parent_portal_enriched_http.py` |
| EL-06 | 1 compte utilisateur ↔ 1 élève ; rattachement réservé ADMIN | DB + HTTP | migration_030 (`UNIQUE (tenant_id, student_id)`), `student_portal.py` | `test_student_portal_http.py` |

## Scolarité et calendrier

| ID | Règle | Application | Preuve | Test |
|---|---|---|---|---|
| SC-01 | Une seule année ACTIVE par tenant | DB | index partiel `uq_academic_year_active` (migration 020) | `test_school_years_assignments_http.py` |
| SC-02 | Année : DRAFT → ACTIVE → CLOSED strict | DOM | `academic_year.py` | `tests/unit/domain/entities/test_academic_year.py` |
| SC-03 | Période créée uniquement dans une année non CLOSE, contenue dans l'année, avec calendrier actif, sans chevauchement | APP + DB | `create_academic_period.py`, migration 048 (triggers) | `test_academic_catalogues_http.py` |
| SC-04 | Une seule affectation ACTIVE par élève (conflit → 409) | DB + APP | `uq_student_assignment_active`, `ActiveConflictError` | `test_school_years_assignments_http.py` |
| SC-05 | Inscription : élève actif, année non CLOSE, pas de doublon actif | APP | `enroll_student.py` | `test_sqlite_enrollment_repository.py` |
| SC-06 | Transfert interne atomique (inscription clôturée INTERNAL_TRANSFER + nouvelle) | APP + DB | `TransferEnrollment`, migration 054 | `test_sqlite_enrollment_repository.py::test_internal_transfer_is_atomic_and_preserves_both_enrollment_records` |
| SC-07 | Promotion exige délibération VALIDATED + décision ADMITTED + année cible ACTIVE | APP | `apply_student_promotion.py` | `test_apply_student_promotion.py`, `test_student_promotion_http_isolated.py` |

## Résultats et délibérations

| ID | Règle | Application | Preuve | Test |
|---|---|---|---|---|
| RE-01 | Dossier académique : DRAFT ou VALIDATED ; interdiction de modifier un dossier validé | DOM | `student_academic_record.py` (`with_subject_result`) | `test_student_academic_record.py` |
| RE-02 | Nouvelle version du dossier : exige VALIDATED, repasse en DRAFT (version+1) | DOM | `create_new_version()` | idem |
| RE-03 | Correction : agrégés recalculés côté serveur, jamais pris du client | APP | `correct_academic_record.py` (commentaire l.30-34) | `test_correct_academic_record.py` |
| RE-04 | Note saisissable seulement si : élève actif, période ACTIVE, affectation active, matière assignée à la classe ; coefficient résolu serveur | APP | `add_subject_result.py` | `test_add_subject_result.py` |
| RE-05 | Historique immuable des modifications de dossier | DB | migration 019 (`student_academic_record_history`) | `test_academic_record_http_sqlite.py` |
| DE-01 | Une délibération par (tenant, élève, période, version dossier, version délibération) | DB | migration_028 UNIQUE | `test_deliberation_save_idempotency.py`, `test_deliberation_concurrency_multiprocess.py` (11 tests, 2 processus) |
| DE-02 | Préparation répétée pour la même version du dossier = idempotente (retour de l'existante) ; version nouvelle = nouvelle délibération | APP + INFRA | `prepare_deliberation.py`, `save()` avec résolution de conflit UNIQUE | idem |
| DE-03 | Une délibération REJECTED bloque la préparation sur la même version du dossier | APP | `prepare_deliberation.py` (ValueError) | idem |
| DE-04 | Validation/rejet : `BEGIN IMMEDIATE` + garde sur version attendue → une seule transition concurrente, un seul événement d'audit | INFRA | `sqlite_deliberation_repository.py` (validate/reject) | `test_deliberation_concurrency_multiprocess.py` |
| DE-05 | La délibération exige un dossier VALIDATED à la même version au moment de la validation (409 sinon) | APP | `validate_deliberation.py` | `test_validate_deliberation.py` |
| RE-06 | Contestation de notes : workflow SUBMITTED → UNDER_REVIEW → ACCEPTED/REJECTED, statuts contraints en base | DB + DOM | migration_042, `grade_dispute.py` | `test_academic_grade_disputes_http.py` (10 tests) |

## Bulletins

| ID | Règle | Application | Preuve | Test |
|---|---|---|---|---|
| BU-01 | Bulletin : snapshot des données avec hash obligatoire (`snapshot_hash`) | DOM | `report_card.py` | `tests/unit/academic/domain/entities/test_report_card.py` |
| BU-02 | Préparation exige dossier VALIDATED + délibération cohérente | APP | `prepare_report_card.py` | `test_report_cards_http.py` |
| BU-03 | Statuts DRAFT/ISSUED/SUPERSEDED ; ISSUED exige auteur + date ; correction = nouvelle version, l'ancienne devient SUPERSEDED | DOM + APP | `replace_with_correction`, migration 031 (UNIQUE tenant/student/period/report_version) | `test_report_cards_http.py` |
| BU-04 | Un parent ne consulte que les bulletins ISSUED de ses enfants (403 sinon) | APP + INFRA | `list_published_for_student` (SQL `AND status='ISSUED'`), `is_parent_of` | `test_parent_portal_http.py` |
| BU-05 | PDF refusé pour tout bulletin non ISSUED | INFRA | `pdf_report_card_renderer.py` | `test_report_cards_http.py` |

## Finances

| ID | Règle | Application | Preuve | Test |
|---|---|---|---|---|
| FI-01 | Devises limitées à USD/CDF ; montants Decimal > 0, max 2 décimales | DOM + DB | `money.py`, CHECK migration 024 | `test_billing_service.py` |
| FI-02 | FeeType : DRAFT non assignable ; publication puis ARCHIVED/SUPERSEDED ; snapshot immutable du prix à l'attribution | DB + DOM | migrations 026/027/032/033, `_transition` | `test_billing_service.py`, `test_billing_http.py` |
| FI-03 | Applicabilité CLASS : classe cible obligatoire et exclusive (triggers de cohérence) | DB | migration_033 | `test_billing_service.py` (snapshot, classe cible, cross-tenant) |
| FI-04 | Un paiement ne dépasse pas le solde de la charge (CONFIRMED − contre-passations), devise cohérente | APP | `record_payment` (l.395-535) | `test_billing_advanced_http.py` |
| FI-05 | Idempotence des paiements par `idempotency_key` : clé réutilisée avec montant/charge différents = rejet | APP | `record_payment` | `test_billing_advanced_http.py` (conflit de clé) |
| FI-06 | Paiements et reçus immuables en base (triggers no-update/no-delete) ; correction par contrepassation uniquement | DB | migrations 036/037/038 | `test_billing_advanced_http.py` (double reversal rejeté) |
| FI-07 | Correction de paiement : raison obligatoire, rôles ADMIN/DIRECTION/ACCOUNTANT (défense en profondeur HTTP + domaine) | HTTP + DOM | `FINANCE_ENTRY_ROLES` (`auth.py:22`), `allowed_roles` + `reason_required` (`lifecycle.py:35-37`) | `test_billing_rbac_http.py::test_cashier_cannot_correct_payment` |
| FI-08 | CASHIER peut encaisser sur charge existante, ne peut ni créer de charge ni corriger un paiement | HTTP | `POST /billing/payments` (`_finance`), `POST /billing/charges` (`_finance_entry`) | `test_billing_rbac_http.py` (test_cashier_can_record_payment_on_existing_charge, test_cashier_cannot_create_charge) |
| FI-09 | Annulation/solder d'une charge : ADMIN/DIRECTION motivés, seulement si aucun paiement | HTTP + DOM | `Charge.cancel()/write_off()` (`_close`), `require_role` | `test_fifty_decisions_lifecycles_http.py::test_deliberation_rejection_and_billing_charge_close` |
| FI-10 | Relances d'arriérés journalisées (canal contraint), sans envoi automatique | DB + APP | migration 041, `record_arrear_reminder` | `test_billing_arrears_reminders_http.py` |

## Identité, RBAC et multi-tenant

| ID | Règle | Application | Preuve | Test |
|---|---|---|---|---|
| RB-01 | 7 rôles : ADMIN, DIRECTION, PROF, STUDENT, PARENT, ACCOUNTANT, CASHIER (TEACHER normalisé en PROF) | DOM | `membership.py` l.23-38 | `test_membership_role_assignment_http.py` |
| RB-02 | L'autorisation repose sur le membership actif du tenant vérifié serveur, jamais sur un rôle client | HTTP | `require_role` (`auth.py:87-118`), `get_tenant_context` (vérifie tenant actif + membership actif) | tests RBAC transverses (82 usages) |
| RB-03 | Attribution de rôle : ADMIN/DIRECTION seulement, uniquement ACCOUNTANT/CASHIER, jamais soi-même, jamais cross-tenant | DOM + APP | `Membership.assign_role` (l.147-186), `AssignMembershipRole` (tenant check) | `test_membership_role_assignment_http.py` (8 tests dont cross-tenant et auto-attribution) |
| RB-04 | Toute transition de membership/charge/paiement/délibération émet un événement d'audit lifecycle avec acteur, rôle, motif si requis | INFRA + DB | `SQLiteLifecycleAuditRepository.save_event` (même transaction), migration 051 | tests RBAC + lifecycles |
| MT-01 | Toutes les données métier sont scoppées par `tenant_id` (PK/FK composites, WHERE paramétré) | DB | 23 repositories échantillonnés ; migrations 002-008/013/016/047 | 16+ fichiers de tests cross-tenant ; `test_students_http.py::test_admin_lists_only_students_from_active_tenant` |
| MT-02 | Contexte tenant : jeton de sélection à usage unique (anti-replay persistant), tenant et membership vérifiés actifs serveur | APP | `select_tenant_context.py`, migration 039 | `test_select_tenant.py` |
| MT-03 | Accès défendu si membership non ACTIVE (`grants_access`) | DOM | `MembershipStatus.grants_access` | `test_tenant_access.py` |

## Communication

| ID | Règle | Application | Preuve | Test |
|---|---|---|---|---|
| CO-01 | Annonces : DRAFT → PUBLISHED → ARCHIVED, cohérence lifecycle contrainte en base | DB + DOM | migration 055, `lifecycle_announcement.py` | `test_communications_http.py` |
| CO-02 | Publication/archive réservées ADMIN/DIRECTION ; lecture des publiées ouverte à tout utilisateur authentifié (filtrage par rôle) | HTTP | `communications.py` | idem |

## Règles attendues mais absentes (à arbitrer)

| Constat | Preuve d'absence |
|---|---|
| Fenêtre/période d'inscription (seule l'année CLOSED bloque) | `enroll_student.py` |
| Une dispute ACCEPTÉE modifie la note (aucun chaînage vers la correction) | migration_042 (choix documenté), `grade_disputes.py` |
| Création de classes/options via l'API | 0 use case `CreateAcademicClass`/`AcademicOption` |
| Emplois du temps, curriculum, bibliothèque, RH/paie | grep 0 hit, 0 table (45 tables en base) |
| Notification automatique (email/SMS/push) sur événement métier | `record_arrear_reminder` journalise sans envoyer ; seul usage Brevo = email de bienvenue |
