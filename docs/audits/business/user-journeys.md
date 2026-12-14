# Parcours utilisateurs vérifiés

Dépôt : `E:\EduNova-projet`, HEAD `79d27c3`. Chaque parcours est décrit tel que le code le permet réellement ; les ruptures sont signalées avec leur preuve.

## Parcours 1 — Inscription d'un établissement et mise en service

```
POST /auth/register-establishment (201)
  → tenants + users + memberships (ADMIN) en une transaction
  → email de bienvenue Brevo (si clé configurée, échec silencieux)
→ POST /auth/tenant-selection → jeton à usage unique → contexte tenant
```

| Étape | État | Détail |
|---|---|---|
| Inscription | Opérationnel | `RegisterEstablishment` (slug serveur, Argon2id, rate-limit 5/900 s, rollback atomique) |
| Sélection du tenant | Opérationnel | anti-replay persistant (migration 039) |
| Configuration initiale | **Rupture** | Aucune classe, matière, année, période ni profil d'établissement provisionnés. Les classes ne sont même pas créables via l'API (voir Parcours 2) |
| Mise en service réelle | **Bloquée côté produit** | Nécessite des insertions SQL manuelles (preuve : les tests d'intégration insèrent les classes en SQL brut, ex. `test_billing_assign_class_http.py:40`) |

**Verdict : le parcours « de zéro à opérationnel » n'est pas bouclé dans le produit.**

## Parcours 2 — Configuration académique (admin)

```
Années (créer → activer → clôturer)        OK UI (EnrollmentsPage) + API
Périodes + calendriers                     OK UI (AcademicCataloguesPage)
Matières (CRUD)                            OK UI
Classes                                    ÉCHEC : lecture seule (GET /classes)
                                           aucune création API ni UI
Options                                    ÉCHEC : aucune exposition REST
Affectation matières → classe (coefficients) OK UI + API
```

**Rupture critique** : sans création de classes, les affectations élèves, les présences, les notes et la facturation par classe restent inaccessibles depuis l'interface (preuves : `academic_catalogues.py` ne couvre que subjects+periods ; 0 use case `CreateAcademicClass`).

## Parcours 3 — Admission d'un élève

```
Créer l'élève (POST /students)             OK UI + API (doublons détectés)
Importer en masse (CSV preview/commit)     API OK, UI absente
Inscrire (POST /enrollments)               API seulement — UI absente
Affecter à une classe (POST /student-assignments)  OK UI (EnrollmentsPage pilote ce flux)
```

**Ruptures** : la création d'inscription (`POST /enrollments`) n'a aucun consommateur frontend (grep 0) ; l'import CSV n'a aucune UI ; pas de fenêtre d'inscription (seule l'année CLOSED bloque).

## Parcours 4 — Scolarité courante (notes)

```
Créer dossier (POST /academic-records)      ADMIN only
Saisir notes par matière (POST /{s}/{p}/subjects)  ADMIN only
Valider (POST .../validate)                 ADMIN
Corriger (POST .../correct, motif)          ADMIN (recalcul serveur)
Contester (POST /academic/disputes)         STUDENT/PARENT/TEACHER
  → review → resolve (ACCEPTED/REJECTED)    ADMIN/DIRECTION
```

**Rupture structurante** : le PROF ne peut ni créer ni saisir ni corriger un dossier — toutes les routes d'écriture académique sont ADMIN (grep `require_role("PROF")` sur les routes d'écriture = 0). Le portail enseignant est une vue lecture seule de ses affectations. La contestation ACCEPTÉE n'entraîne aucune modification de note (choix documenté migration 042).

## Parcours 5 — Délibération et bulletin

```
Préparer la délibération (GET .../deliberation, ADMIN)   OK idempotent
Valider (POST /deliberations/{id}/validate, ADMIN/DIRECTION)  OK verrouillé 409
Rejeter (POST .../reject, motif)                          OK, bloque la version du dossier
Préparer le bulletin (POST /report-cards/.../prepare)     API seulement
Publier (POST /report-cards/{id}/publish)                 API seulement
Corriger (POST .../correct → SUPERSEDED)                  API seulement
Télécharger le PDF (GET /report-cards/{id}/pdf)           Élève OK, Parent OK (via portail)
```

Le document officiel est réel (fpdf2, snapshot haché, refus si non ISSUED) mais **son émission est impossible depuis l'interface** (aucun bouton prepare/publish/correct dans le frontend, grep confirmé). Le PDF affiche des UUID de matières plutôt que leurs noms.

## Parcours 6 — Encaissement (guichet)

```
Créer la charge (POST /billing/charges)         ADMIN/DIRECTION/ACCOUNTANT
Publier le catalogue + attribuer les frais       ADMIN/DIRECTION (snapshots)
Encaisser (POST /billing/payments)               + CASHIER (idempotent, devise contrôlée)
Reçu (GET /billing/receipts/{num}/pdf)           PDF généré (une ligne de texte)
Corriger un paiement (POST .../correction)       ADMIN/DIRECTION/ACCOUNTANT, contrepassation motivée
Annuler / solder une charge                      ADMIN/DIRECTION, si aucun paiement
Relancer un arriéré (POST /arrears/{id}/reminders)  journalisé, aucun envoi
```

Parcours fiable (immutabilité DB par triggers, audit lifecycle, RBAC testé). Le reçu PDF est trop pauvre pour être remis à un parent en l'état.

## Parcours 7 — Parent

```
Connexion → sélection du tenant → GET /parent-portal/students   OK
Bulletins de l'enfant (ISSUED uniquement, 403 sans lien)        OK
Téléchargement PDF du bulletin                                  OK
Résumé IA du bulletin (contrôle de filiation)                   OK (fallback heuristique si pas de clé)
Présences de l'enfant (GET .../attendance)                      API OK — UI parent non branchée
Situation financière (GET .../billing/summary)                  API OK — UI parent non branchée
```

**Ruptures d'affichage** : deux endpoints existants (présences, situation financière) ne sont appelés par aucun service frontend parent (`parent-portal.service.ts`). Le résumé IA contient une phrase d'assiduité codée en dur sans données réelles de présence.

## Parcours 8 — Élève

```
Connexion → HomePage → StudentPortalPage
Profil (GET /me/student)                          OK
Périodes (GET /me/student/academic-periods)       OK
Résultats par période (GET .../academic-records)  OK
Présences (GET .../attendance/{period})           OK
Bulletins + PDF (GET /report-cards, .../pdf)      OK (téléchargement blob)
Soumettre une contestation de note                OK (POST /academic/disputes)
```

Parcours complet et testé (`test_student_portal_http.py`, `StudentPortalPage.test.tsx`). Aucun accès finances pour l'élève (probablement volontaire — à confirmer).

## Parcours 9 — Enseignant

```
Connexion → HomePage → TeacherPortalPage
Consulter ses affectations (GET /teacher/assignments)   OK
Soumettre une contestation de note                      OK
Tout le reste (saisie de notes, présences, listes d'élèves)  INDISPONIBLE
```

Le portail enseignant est une vue de consultation ; le métier « enseignant saisit, direction valide » n'existe pas dans le produit.

## Parcours 10 — Communication

```
Rédiger/publier une annonce (API)              OK (lifecycle contraint en base)
Lire les annonces                              ÉCHEC : aucune UI (grep frontend = 0)
Notifications in-app                           ÉCHEC : aucune (Topbar testée sans cloche)
Email/SMS automatique sur événement            ÉCHEC : aucun flux branché (Brevo = email de bienvenue seulement)
Paiement en ligne / Mobile Money               ÉCHEC : stub, aucune route webhook
```

## Parcours 11 — Mobile

```
App Flutter élève : login + dashboard portail (client http réel)
Session en mémoire (perdue au redémarrage) ; aucune donnée hors ligne
PWA web : shell pré-caché ; données API network-only
```

Le « hors ligne » est réduit au chargement de l'interface : aucune note, bulletin ou présence consultable sans réseau.

## Synthèse des parcours

| Parcours | Bouclé dans le produit ? |
|---|---|
| 1. Inscription établissement → mise en service | Non (configuration initiale manquante, classes non créables) |
| 2. Configuration académique | Non (classes/options non créables) |
| 3. Admission élève | Partiellement (inscriptions et import sans UI) |
| 4. Scolarité courante (notes) | Non pour l'enseignant (ADMIN uniquement) |
| 5. Délibération → bulletin | Non (émission API-only) ; consultation OK |
| 6. Encaissement | Oui (reçu PDF à enrichir) |
| 7. Parent | Partiellement (bulletins/IA OK ; présences/finances non affichées) |
| 8. Élève | Oui |
| 9. Enseignant | Non (consultation seule) |
| 10. Communication | Non (annonces invisibles, notifications absentes) |
| 11. Mobile / hors ligne | Non (en ligne uniquement) |
