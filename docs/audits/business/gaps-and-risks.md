# Lacunes et risques (consolidés)

Dépôt : `E:\EduNova-projet`, HEAD `79d27c3`. Chaque entrée : constat, preuve, conséquence, gravité, dépendances. Classées par gravité décroissante.

## Critiques

### G1 — Aucune création de classes/options via le produit
- **Preuve** : 0 use case `CreateAcademicClass`/`CreateAcademicOption` ; `academic_catalogues.py` couvre uniquement subjects+periods ; les tests insèrent les classes en SQL brut (`test_billing_assign_class_http.py:40`).
- **Conséquence** : un établissement ne peut pas démarrer ; `GET /classes` restera vide sans SQL manuel, bloquant affectations élèves, présences, notes et facturation par classe. Le parcours « de zéro à opérationnel » est rompu.
- **Dépendances** : G4 (provisioning), inscriptions, présences, facturation.

### G2 — Mobile Money / paiement en ligne : stub présenté comme intégré
- **Preuve** : `flutterwave_payment_gateway.py` (réponses codées en dur, `print()`, webhook « mock » retournant True) ; aucun provider Orange/MTN/Wave ; Stripe réel mais 0 consommateur ; 0 route webhook dans `src/presentation/api/routes/` ; `src/integrations/README.md` : « Payments ❌ Not Implemented ».
- **Conséquence** : impossible d'encaisser en ligne ; toute démonstration de paiement Mobile Money est un faux succès. Risque de décision produit fondée sur un artefact mock.
- **Dépendances** : module billing (réconciliation), G11 (webhooks).

## Élevées

### G3 — Portail enseignant sans aucun outil opérationnel
- **Preuve** : toutes les routes d'écriture académique sont `require_role("ADMIN"[,"DIRECTION"])` (grep `require_role("PROF")` sur les écritures = 0) ; `TeacherPortalPage` n'appelle que `GET /teacher/assignments`.
- **Conséquence** : le workflow « l'enseignant saisit, la direction valide » n'existe pas ; l'ADMIN cumule saisie et validation (perte du contrôle à 4 yeux) et devient un goulot d'étranglement.
- **Dépendances** : teacher_assignments (vérification d'affectation dans le use case), academic_records.

### G4 — Bulletins impossibles à émettre depuis l'interface
- **Preuve** : aucune UI n'appelle `POST /report-cards/.../prepare|publish|correct` (grep frontend) ; les routes de consultation sont réservées STUDENT.
- **Conséquence** : le document officiel (réel, haché, infalsifiable) ne peut pas être produit sans outil externe (curl/Swagger).
- **Dépendances** : délibérations (déjà opérationnelles), renderer PDF.

### G5 — Emplois du temps absents
- **Preuve** : 0 table, 0 route, 0 entité, 0 page (seuls faux positifs : prompt IA, `scheduled_at`, Jitsi).
- **Conséquence** : fonction cœur d'un SIE absente ; les présences fonctionnent sans référence aux créneaux.
- **Dépendances** : teacher_assignments, classes, périodes.

### G6 — Flux d'inscriptions/transferts sans UI ni garde-fou de période
- **Preuve** : grep `//enrollments` dans le frontend = 0 ; `EnrollStudent` ne vérifie que `year.status is CLOSED` ; pas de test HTTP du router.
- **Conséquence** : transferts, sorties et diplomations exécutables uniquement par appels API manuels ; aucune fenêtre d'inscription contrôlée.
- **Dépendances** : G1, délibérations (promotion).

### G7 — Communication sans écran ni diffusion
- **Preuve** : `GET /announcements/published` n'est appelé par aucune page (grep 0) ; aucune notification in-app (Topbar testée sans cloche) ; Brevo branché sur le seul email de bienvenue ; relances d'arriérés journalisées sans envoi (`record_arrear_reminder`).
- **Conséquence** : les annonces publiées sont invisibles pour tous ; la promesse de communication multicanale n'est pas tenue.
- **Dépendances** : G11 (wiring Brevo/Firebase).

### G8 — Aucun export de données (tous domaines)
- **Preuve** : grep `export|xlsx|csv` dans src/ et frontend/ = 0 endpoint ; ni openpyxl ni pandas dans pyproject.
- **Conséquence** : états de classe, états financiers, arriérés : tout reporting externe exige un accès direct à la base SQLite.
- **Dépendances** : listes existantes (`GET /billing/payments`, `/arrears`, `/students`).

### G9 — Scalabilité SaaS limitée par SQLite
- **Preuve** : un fichier SQLite unique par déploiement (`database.py`), verrou d'écriture unique, pas de réplication/sharding ; l'isolation repose sur chaque repository (23 vérifiés, aucun test de propriété global).
- **Conséquence** : l'isolation inter-établissements est solide et testée aujourd'hui, mais la plateforme ne montera pas à un grand nombre d'établissements concurrents en écriture ; une omission future de filtre `tenant_id` dans un nouveau repository ne serait détectée par aucun garde-fou automatique.
- **Dépendances** : toutes migrations ; choix d'infrastructure.

## Moyennes

### G10 — IA pédagogique non traçable
- **Preuve** : `pedagogical_ai_service.py` (Gemini réel via HTTPSConnection + fallback heuristique) ; aucune table `ai_*` ; clé API lue par `os.getenv` hors `Settings` ; fallback silencieux.
- **Conséquence** : les conseils générés (accompagnant les bulletins) ne sont ni historisés ni auditables ; l'appelant ne sait pas s'il parle à un LLM ou au moteur heuristique.
- **Dépendances** : report_cards, parent links.

### G11 — Intégrations : 2 providers réels, 8 stubs, 0 consommateur métier
- **Preuve** : `stripe_payment_gateway.py` et `brevo_notification_service.py` réels ; Moodle/Google Calendar/Jitsi/PostHog/Firebase/Courier/Flutterwave/Google Classroom à `print()` ; `src/integrations/application/use_cases/` et `infrastructure/repositories/` vides ; aucune table `integration_providers` (migration 047 = intégrité FK enrollments, constat « IntegrationProvider » infirmé).
- **Conséquence** : le module existe structurellement mais n'est atteignable par aucun flux métier ; risque de sur-estimation du produit.
- **Dépendances** : G2, G7.

### G12 — Reçus PDF et bulletins PDF pauvres
- **Preuve** : reçu = PDF 1.4 à la main, une ligne de texte ; bulletin = `subject_id` (UUID) au lieu du nom, pas de nom élève ni logo.
- **Conséquence** : documents difficilement présentables aux familles.
- **Dépendances** : fpdf2 (déjà présent).

### G13 — Mobile et hors ligne
- **Preuve** : `mobile/student_app/` Flutter réel mais `MemorySessionStore` (« Replace this adapter ... before production »), aucun cache ; PWA `sw.js` exclut explicitement les API.
- **Conséquence** : session mobile perdue à chaque redémarrage ; aucune donnée métier hors connexion.
- **Dépendances** : student_portal, auth.

### G14 — Dashboard Direction sans test backend
- **Preuve** : `GetDirectionDashboard` non couvert (grep tests = 0) alors qu'il calcule le taux de recouvrement avec déduction des contre-passations.
- **Conséquence** : calcul financier sensible sans filet de régression.
- **Dépendances** : billing.

### G15 — Frontend en retrait sur le backend (somme des trous d'UI)
- **Preuve** : élèves (pas de PUT/lifecycle/import dans `student.service.ts`), affectations enseignant (pas d'écran admin), import CSV sans UI, unlink parent/élève impossible (pas de DELETE), presences/finances parent non branchées.
- **Conséquence** : des fonctions backend saines restent inaccessibles aux utilisateurs finaux ; opérations de scolarité nécessitant des appels API manuels.
- **Dépendances** : G3, G4, G6.

### G16 — Incohérences techniques de statut
- **Preuve** : colonne `academic_deliberations.status` (CHECK PREPARED/VALIDATED/SUPERSEDED) déconnectée de `lifecycle_status` (le rejet ne met à jour que `lifecycle_status`) ; `students` : `active` coexiste avec `lifecycle_status` ; billing : statuts legacy PUBLISHED/ARCHIVED traduits dans `__post_init__`.
- **Conséquence** : risque de confusion pour toute lecture SQL directe ou outil BI ; dette de nommage.
- **Dépendances** : migrations futures.

## Faibles

### G17 — Disputes acceptées sans effet sur les notes
- **Preuve** : migration_042 (choix documenté) ; aucun chaînage `ResolveGradeDispute(ACCEPTED)` → `CorrectAcademicRecord`.
- **Conséquence** : une contestation acceptée n'aboutit à rien de concret sans action manuelle de l'admin.

### G18 — Préparation de délibération exposée en GET
- **Preuve** : `GET /academic-records/{s}/{p}/deliberation` crée/charge des données persistées.
- **Conséquence** : effet de bord sur une méthode censée être sûre (préchargement, robots, retries HTTP).

### G19 — Profil d'établissement et alias
- **Preuve** : `school_profile` créé seulement à la première mise à jour ; `src/tenancy/.../register_establishment.py` = ré-export trompeur ; pas de provisionnement initial.

### G20 — Curriculum absent
- **Preuve** : grep curriculum/syllabus = 0 ; seul artefact proche = `class_subjects` (coefficients).
- **Conséquence** : impossible de représenter un programme officiel (volume horaire, contenus).
