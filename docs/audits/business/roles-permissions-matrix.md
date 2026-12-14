# Matrice rôles × permissions (vérifiée dans le code)

Dépôt : `E:\EduNova-projet`, HEAD `79d27c3`. Sources : `src/presentation/api/dependencies/auth.py` (`require_role`, `FINANCE_ROLES`, `FINANCE_ENTRY_ROLES`, `FINANCE_MANAGEMENT_ROLES`), les 82 usages de `require_role*` dans les 22 fichiers de routes, `src/tenancy/domain/entities/membership.py` (7 rôles), frontend `frontend/src/features/auth/permissions.ts` (miroir non autoritatif).

## Rôles

| Rôle | Usage constaté |
|---|---|
| ADMIN | Administration complète du tenant, écriture académique, gestion des memberships (approve/suspend/revoke seul), rattachement compte élève |
| DIRECTION | Supervision académique, validation/rejet délibérations et bulletins, finances complètes, gestion memberships partagée |
| PROF (TEACHER) | Consultation de ses affectations, soumission de contestations de notes |
| STUDENT | Portail élève, consultation de ses données, soumission de contestations |
| PARENT | Portail parent (bulletins ISSUED, résumé IA, présences et finances via API), contestations |
| ACCOUNTANT | Création de charges, encaissement, correction de paiements |
| CASHIER | Encaissement uniquement |

## Matrice par module

| Module / action | ADMIN | DIRECTION | PROF | STUDENT | PARENT | ACCOUNTANT | CASHIER | Source |
|---|---|---|---|---|---|---|---|---|
| Inscription établissement | (public) | — | — | — | — | — | — | `POST /auth/register-establishment` |
| Sélection du contexte tenant | X | X | X | X | X | X | X | `select_tenant_context.py` (membership actif requis) |
| Gestion memberships (approve/suspend/revoke) | X (revoke seul) | X (sauf revoke) | — | — | — | — | — | `memberships.py` |
| Attribution ACCOUNTANT/CASHIER | X | X | — | — | — | — | — | `POST /memberships/{id}/role`, `Membership.assign_role` (RB-03) |
| Création d'utilisateur dans un tenant | — (absent) | — | — | — | — | — | — | Aucun flux d'invitation |
| Années académiques (créer/activer/clôturer) | X | X | — | — | — | — | — | `academic_years.py` |
| Périodes et calendriers | X | X (lecture admin only pour calendriers) | — | — | — | — | — | `academic_catalogues.py`, `academic_calendars.py` |
| Matières (CRUD) | X | — | — | — | — | — | — | `academic_catalogues.py` |
| Affectation matière-classe | X | — | — | — | — | — | — | `POST /classes/{id}/subjects` |
| Consultation classes | X | X | — | — | — | — | — | `GET /classes` |
| Création classes/options | — (absent du produit) | — | — | — | — | — | — | 0 route |
| Élèves : liste/détail | X | X | — | — | — | X | X | `GET /students` (`require_finance_role`) |
| Élèves : création/modification | X | X | — | — | — | — | — | `POST/PUT /students` (`require_finance_manager_role`) |
| Cycle de vie élève (suspend/graduate/withdraw) | X | X | — | — | — | — | — | `POST /students/{id}/...` |
| Import CSV d'élèves | X | — | — | — | — | — | — | `POST /students/import/*` (`require_role("ADMIN")`) |
| Inscriptions, transferts, promotions | X | X | — | — | — | — | — | `enrollments.py`, `student_assignments.py` |
| Affectations enseignant (créer/révoquer) | X | X | — | — | — | — | — | `teacher_assignments.py` |
| Affectations enseignant (consultation perso) | — | — | X | — | — | — | — | `GET /teacher/assignments` |
| Dossier académique (créer/saisir notes/valider/corriger) | X | X (validate/correct) | — | — | — | — | — | `academic_records.py` — **PROF exclu de toute écriture** |
| Consultation dossier académique | X | X | — | X (sien) | — | — | — | `GET /academic-records/...` |
| Contestation de notes (soumission) | X | X | X | X | X | — | — | `POST /academic/disputes` |
| Contestation (review/resolve) | X | X | — | — | — | — | — | `grade_disputes.py` |
| Délibérations (préparer/valider/rejeter) | X | X (validate/reject) | — | — | — | — | — | `academic_records.py` |
| Bulletins (préparer/publier/corriger) | X | X | — | — | — | — | — | `report_cards.py` |
| Bulletin consultation + PDF | — | — (non autorisé) | — | X (sien) | X (enfants, ISSUED) | — | — | `GET /report-cards/{id}/pdf` (STUDENT), `parent_portal.py` (PARENT) |
| Catalogue de frais (créer/publier/attribuer) | X | X | — | — | — | — | — | `billing.py` |
| Création de charges | X | X | — | — | — | X | — | `POST /billing/charges` (`_finance_entry`) |
| Encaissement (paiements) | X | X | — | — | — | X | X | `POST /billing/payments` (`_finance`) |
| Correction de paiement (contrepassation) | X | X | — | — | — | X | — | `POST /billing/payments/{id}/correction` (`_finance_entry` + `allowed_roles` domaine) |
| Annulation / solder une charge | X | X | — | — | — | — | — | `POST /billing/charges/{id}/cancel|write-off` |
| Soldes, arriérés, paiements (lecture) | X | X | — | — | — | X | X | `GET /billing/*` |
| Reçu PDF | X | X | — | — | — | X | X | `GET /billing/receipts/{num}/pdf` |
| Relance d'arriéré (journal) | X | X | — | — | — | X | X | `POST /arrears/{charge_id}/reminders` |
| Présences (saisir/corriger) | X | X (saisie) | — | — | — | — | — | `attendance.py` (correction `_admin`) |
| Présences (consultation) | X | X | — | X (sien) | X (enfants) | — | — | `GET /attendance/*`, `parent_portal.py` |
| Annonces (rédiger/publier) | X | X | — | — | — | — | — | `communications.py` |
| Annonces (lecture publiées) | X | X | X | X | X | X | X | `GET /announcements/published` |
| Dashboard Direction | X | X | — | — | — | — | — | `GET /dashboard/direction` |
| IA : feedback bulletin / diagnostic risque | X | X | — | — | — | — | — | `ai_pedagogical.py` (`_staff`) |
| IA : résumé parent | — | — | — | — | X (enfants, filiation vérifiée) | — | — | `GET /parent-portal/.../ai-summary` |
| Profil établissement (lecture/écriture) | X | X | — | — | — | — | — | `school_profile.py` |
| Portail élève (`/me/student*`) | — | — | — | X | — | — | — | `student_portal.py` |
| Portail parent (`/parent-portal*`) | — | — | — | — | X | — | — | `parent_portal.py` |
| Analyse de risque académique | X | — | — | — | — | — | — | `academic_risk.py` (`_admin`) |
| Lien parent-élève (création) | X | X | — | — | — | — | — | `POST /parent-links` |
| Lien compte élève (création) | X | — | — | — | — | — | — | `POST /student-links` (ADMIN only) |

## Observations de contrôle

1. **Cohérence frontend/backend** : `permissions.ts` reproduit la matrice avec le commentaire « le backend reste l'autorité » ; les modifications non commitées (`permissions.ts`, `FinancePage.tsx`) alignent l'UI sur le RBAC financier de la phase 3.2.
2. **Défense en profondeur financière** : les rôles sont vérifiés à la fois par dépendance HTTP et par `allowed_roles` dans les transitions de domaine (`src/shared/domain/lifecycle.py`), avec événement d'audit dans la même transaction.
3. **Lacunes de matrice** : PROF absent de toute écriture académique (parcours enseignant inopérant) ; aucun flux d'invitation pour créer des memberships ACCOUNTANT/CASHIER (l'attribution suppose un membership existant) ; `users.role` global coexiste avec `membership.role` sans synchronisation (seul le membership est autoritatif).
4. **Consultation bulletins** : les routes `GET /report-cards/{id}` et `/pdf` sont réservées au rôle STUDENT — un ADMIN/DIRECTION ne peut pas consulter un bulletin par ces routes (écart probablement involontaire, à arbitrer).
