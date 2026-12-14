# Inventaire fonctionnel EduNova (code réel)

Dépôt : `E:\EduNova-projet`, branche `fix/security-rbac-integrity-phase-3`, HEAD `79d27c3`. Lecture seule.

Vue d'ensemble : backend FastAPI (Clean Architecture DDD : 11 modules sous `src/`), 23 fichiers de routes API, 89 use cases, 56 migrations, 283 fichiers de tests Python ; frontend React 19 + Vite + PandaCSS (13 features), application mobile Flutter (`mobile/student_app/`).

Légende : **Implémenté** = persistance + use case + route + (idéalement) UI et tests ; **Partiel** = chaîne incomplète (précisé) ; **Stub/Interface seule** = code présent sans effet métier ; **Absent** = inexistant.

## Module identité et tenancy

| Fonctionnalité | État | Preuves |
|---|---|---|
| Inscription d'un établissement (tenant + admin + membership, transaction atomique) | Implémenté | `register_establishment.py` (identity), `SQLiteEstablishmentProvisioningUnitOfWork`, `POST /auth/register-establishment`, tests unitaires + UoW |
| Sélection du contexte établissement (anti-replay persistant) | Implémenté | `select_tenant_context.py`, `ConsumedTokenRepository` (migration 039) |
| Authentification locale (email/mot de passe, Argon2id) | Implémenté | `login_user.py`, `PasswordHasher`, `POST /auth/login` |
| Authentification Google | Implémenté | `issue_google_nonce.py`, `login_with_google.py`, `link_google_identity.py` |
| MFA / TOTP | Implémenté | `enable_two_factor.py`, `verify_login_two_factor.py`, `verify_two_factor.py` |
| Refresh tokens | Implémenté | `refresh_access_token.py`, `logout_user.py`, repository SQLite dédié |
| Gestion des memberships (approve/suspend/reactivate/revoke) | Implémenté | `manage_membership_lifecycle.py`, `memberships.py` (ADMIN/DIRECTION) |
| Attribution des rôles financiers ACCOUNTANT/CASHIER | Implémenté (phase 3.2) | `POST /memberships/{id}/role`, `Membership.assign_role` (anti auto-élévation, tenant-scoped), `test_membership_role_assignment_http.py` (8 tests) |
| Invitation d'un utilisateur inexistant dans un tenant | Absent | Aucun use case/route d'invitation (grep 0) |
| Profil d'établissement (school profile, audité) | Implémenté (création à la première mise à jour, pas provisionné) | `src/school/`, `PUT /school-profile`, migrations 049/050 |

## Module academic — référentiels

| Fonctionnalité | État | Preuves |
|---|---|---|
| Années académiques (DRAFT/ACTIVE/CLOSED, une active par tenant) | Implémenté | `academic_years.py`, index partiel `uq_academic_year_active` (migration 020), UI `EnrollmentsPage` |
| Périodes académiques (DRAFT/ACTIVE/CLOSED, calendrier obligatoire, anti-chevauchement par triggers) | Implémenté | `create_academic_period.py`, migration 048 (4 triggers), UI `AcademicCataloguesPage` |
| Calendriers académiques | Implémenté (lecture ADMIN seulement) | `academic_calendars.py`, migration 048 |
| Matières (CRUD, coefficient figé à la création) | Implémenté | `academic_catalogues.py`, `Subject`, migration 003/017 |
| Classes | Lecture seule persistée — **aucune création API/UI** | `GET /classes`, repos réels, 0 use case de création |
| Options et liaison classe-option | Lecture seule persistée — aucune création API/UI | entités + repos, 0 route d'écriture |
| Affectation matière-classe (coefficient serveur) | Implémenté | `POST /classes/{id}/subjects`, `AssignSubjectToClass`, tests |
| Programmes / curriculum | Absent | grep curriculum/syllabus = 0 |

## Module academic — dossier de l'élève

| Fonctionnalité | État | Preuves |
|---|---|---|
| Élèves (création, mise à jour, matricule unique, détection doublons) | Implémenté | `CreateStudent` (doublons `potential_duplicates`), migration 043 (matricule), 14 tests HTTP |
| Cycle de vie élève (suspend/reactivate/graduate/withdraw) | Implémenté backend, absent de l'UI | `change_student_status.py`, migrations 009/051, `test_fifty_decisions_lifecycles_http.py` |
| Import d'élèves CSV (preview/commit, 2000 lignes, sans UI) | Implémenté backend | `student_import.py`, `_parse_import_csv`, `test_student_import_http.py` (8 tests) |
| Inscriptions (année, doublon actif) | Implémenté backend, sans UI ni gating de période | `enroll_student.py`, `UNIQUE (student_id, academic_year_id)`, migrations 047/053 |
| Transferts (interne atomique / externe) | Implémenté backend, sans UI | `TransferEnrollment`, migration 054, test d'atomicité |
| Affectations élève-classe (DRAFT/ACTIVE/CLOSED, conflit 409) | Implémenté | `student_assignments.py`, `uq_student_assignment_active` (migration 020) |
| Promotion (délibération VALIDATED + ADMITTED, idempotente) | Implémenté | `apply_student_promotion.py`, tests isolés + unitaires |
| Affectations enseignant (PK composite, historique immuable, révocation motivée) | Implémenté backend, UI enseignant en lecture seule | migrations 045/052, `test_teacher_assignment_http.py` |
| Liens parent-élève (FATHER/MOTHER/LEGAL_GUARDIAN) | Implémenté (pas de suppression) | migration 044, `link_parent_student.py` |
| Comptes élèves (1 compte ↔ 1 élève, ADMIN only) | Implémenté | migration 030, `link_student_account.py` |

## Module academic — résultats et évaluation

| Fonctionnalité | État | Preuves |
|---|---|---|
| Dossiers académiques (DRAFT/VALIDATED, versions, historique, correction avec recalcul serveur) | Implémenté | `academic_records.py`, migrations 014/015/016/019, `test_academic_record_http_sqlite.py` |
| Saisie de notes par matière (coefficient via class_subjects, période ACTIVE, affectation active) | Implémenté (ADMIN only) | `add_subject_result.py`, `SubjectResultAdded` |
| Contestations de notes (workflow 4 statuts, motifs) | Implémenté (sans effet sur la note) | `grade_disputes.py`, migration 042, 10 tests |
| Délibérations (préparation idempotente, validation/rejet verrouillés, audit) | Implémenté (corrigé phases 3.3.1/3.3.2) | migration 028 UNIQUE, `DeliberationEngine`, tests multi-processus, `test_fifty_decisions_lifecycles_http.py` |
| Bulletins (préparation snapshot haché, publication, correction SUPERSEDED, PDF fpdf2) | Implémenté backend, **aucune UI d'émission** | `prepare/publish/correct_report_card.py`, migration 031, `pdf_report_card_renderer.py` |
| Présences (saisie unitaire/bulk, correction optimiste, statistiques élève) | Implémenté | migrations 022/023, `AttendanceAnalyzer`, UI `AttendancePage` |
| Analyse de risque académique (moteur non-IA) | Implémenté | `academic_risk_analyzer.py`, `academic_risk.py` (ADMIN) |
| Emplois du temps | Absent | grep 0 hit (hors faux positifs) |

## Module billing

| Fonctionnalité | État | Preuves |
|---|---|---|
| Catalogue de frais (DRAFT/PUBLISHED/ARCHIVED→ACTIVE/SUPERSEDED, applicabilité ESTABLISHMENT/CLASS/STUDENT avec triggers) | Implémenté | migrations 026/027/032/033, `create_fee_type`, `assign_fee_type` |
| Charges (OPEN/PARTIALLY_PAID/SETTLED/CANCELLED/WRITTEN_OFF, annulation/solder ADMIN/DIRECTION motivés) | Implémenté | migration 024, `entities.py`, `close_charge` |
| Paiements (idempotence par clé, contrôle devise/solde, contre-passation motivée, RBAC à 3 niveaux) | Implémenté | `record_payment`/`reverse_payment`, `FINANCE_*` (`auth.py:21-23`), migrations 036/037/038 (immutabilité par triggers), `test_billing_rbac_http.py` |
| Reçus (numérotation, immutabilité DB) | Implémenté (DB) | `billing_receipts`, triggers 036 |
| PDF de reçu | Implémenté mais minimaliste (une ligne de texte) | `GET /billing/receipts/{receipt_number}/pdf` |
| Rappels d'arriérés (journal manuel, sans envoi) | Partiel | migration 041, `POST /arrears/{charge_id}/reminders` |
| Soldes multi-devises (USD/CDF, contre-passations déduites) | Implémenté | `calculate_balances`, `Money`/`Currency` |
| Export CSV/Excel des données financières | Absent | grep 0 |
| Mobile Money / paiement en ligne | Absent (stub Flutterwave, Stripe non branché) | `flutterwave_payment_gateway.py` (mock), 0 route webhook |

## Portails, communication, IA

| Fonctionnalité | État | Preuves |
|---|---|---|
| Dashboard Direction (effectifs, financiers multi-devises, recouvrement) | Implémenté (sans test backend) | `get_direction_dashboard.py`, `DashboardPage.tsx` testée |
| Portail parent (enfants, bulletins ISSUED, PDF, IA) | Implémenté (attendance/billing non branchés dans l'UI) | `parent_portal.py`, `ParentPortalPage.tsx` |
| Portail élève (profil, résultats, présences, bulletins PDF) | Implémenté | `student_portal.py`, `StudentPortalPage.tsx` (271 lignes), tests |
| Portail enseignant (affectations, lecture seule) | Partiel | `teacher_assignments.py`, `TeacherPortalPage.tsx` |
| Annonces (cycle DRAFT/PUBLISHED/ARCHIVED) | Implémenté backend, **aucune UI de lecture** | migration 055, `communications.py`, `test_communications_http.py` |
| Notifications in-app / push / SMS | Absent à l'usage (Brevo réel pour 1 email de bienvenue) | `register_establishment.py:166-181`, stubs Firebase/Courier |
| IA pédagogique (feedback bulletin, diagnostic risque, résumé parent) | Implémenté (Gemini réel + fallback heuristique, non persisté) | `pedagogical_ai_service.py`, 3 use cases, routes `ai_pedagogical.py`, UI `features/ai` |
| Contests de notes côté IA | N/A | voir grade disputes |

## Intégrations, mobile, infrastructure

| Fonctionnalité | État | Preuves |
|---|---|---|
| Stripe (PaymentIntents, webhooks HMAC) | Code réel, **non branché** (0 consommateur) | `stripe_payment_gateway.py`, container l.894-964 |
| Brevo (email/SMS) | Code réel, branché sur le seul email de bienvenue | `brevo_notification_service.py` |
| Flutterwave, Moodle, Google Calendar, Jitsi, PostHog, Firebase, Courier, Google Classroom | Stubs (`print()`, TODO) | `src/integrations/infrastructure/services/`, README « ❌ Not Implemented » |
| Application mobile élève Flutter (en ligne uniquement) | Partiel | `mobile/student_app/` (http client réel, `MemorySessionStore`) |
| PWA (shell pré-caché, API network-only) | Partiel | `frontend/public/sw.js`, `manifest.webmanifest` |
| Hors ligne (données métier) | Absent | aucun IndexedDB/sqflite |
| Bibliothèque / ressources pédagogiques | Absent | grep 0 |
| RH et paie | Absent | grep 0 |
| Exports de données (CSV/Excel, tous domaines) | Absent | grep 0 |

## Comptage synthétique

- **Implémenté de bout en bout (avec UI)** : authentification (local/Google/MFA), années/périodes/calendriers, matières, affectation matière-classe, élèves (création/liste), présences, délibérations (validation/rejet), paiements/charges, dashboard direction, portail parent (bulletins+IA), portail élève, dashboard financier.
- **Implémenté backend seulement (API sans UI)** : lifecycle élèves, inscriptions/transferts, affectations enseignant, import CSV, bulletins (émission), annonces, attribution rôles financiers (UI en cours, non commitée).
- **Absent** : création de classes/options (bloquant), emplois du temps, curriculum, bibliothèque, RH/paie, exports, Mobile Money, hors ligne, notifications in-app.
- **Stubs non productibles** : 8 services d'intégration sur 10, paiement en ligne.
