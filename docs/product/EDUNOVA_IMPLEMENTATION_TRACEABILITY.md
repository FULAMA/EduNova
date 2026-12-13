# EduNova — Matrice de traçabilité fonctionnelle et état d’implémentation

**Version :** 1.0 — photographie du dépôt  
**Date :** 8 décembre 2026  
**Référence :** `main` à `0cfcaeb20b028250d8d6626fbcee333ca72c070c`  
**Statut :** inspection statique du dépôt ; les parcours n’ont pas tous été exécutés en environnement réel.

---

## 1. Convention de statut

- **Présent — API + UI :** route backend et écran frontend identifiés.
- **Présent — API partielle :** capacité backend identifiée, parcours incomplet ou écran absent.
- **Présent — UI partielle :** interface présente, couverture fonctionnelle incomplète.
- **Non identifié :** aucune implémentation correspondante identifiée dans les chemins inspectés ; ne signifie pas preuve absolue d’absence dans tout le dépôt.
- **À valider :** présence du code repérée, fonctionnement de bout en bout non prouvé.
- **PR en attente :** amélioration présente dans une branche de PR, pas encore dans main.

## 2. Matrice de traçabilité

| Workflow / exigence | État observé sur main | Références code principales | Écart principal / action |
|---|---|---|---|
| WF01 — Création de compte | Présent — API + UI | `src/presentation/api/routes/auth.py`, `frontend/src/features/auth/pages/RegisterEstablishmentPage.tsx` | Vérifier le parcours complet et les états d’échec |
| WF01 — Sélection tenant | Présent — API + UI | `src/presentation/api/routes/auth.py`, `frontend/src/features/auth/pages/TenantSelectionPage.tsx` | Tester les comptes multi-établissements et membership inactive |
| WF01 — Configuration complète école | Présent — API partielle | `src/presentation/api/routes/school_profile.py`, `src/presentation/api/routes/academic_years.py`, `src/presentation/api/routes/academic_catalogues.py` | Pas de wizard complet de configuration repéré dans le routeur frontend |
| WF02 — Liste et création élèves | Présent — API + UI | `src/presentation/api/routes/students.py`, `frontend/src/features/students/pages/StudentsPage/StudentsPage.tsx` | UI de création expose prénom, nom, e-mail ; téléphone et matricule disponibles dans le schéma API mais pas dans le formulaire observé |
| WF02 — Détection doublons | Présent — API + UI partielle | `src/presentation/api/routes/students.py`, `StudentsPage.tsx` | Les candidats similaires sont affichés ; confirmer les règles de rapprochement avec les utilisateurs |
| WF02 — Import massif CSV/XLSX | Non identifié | Routes élèves inspectées ; écran liste élèves | Concevoir import, aperçu, rapport d’erreurs, idempotence |
| WF03 — Années scolaires | Présent — API + UI | `src/presentation/api/routes/academic_years.py`, `frontend/src/features/enrollments/EnrollmentsPage.tsx` | Tester ouverture, clôture, chevauchement et année active |
| WF03 — Classes et affectations matières | Présent — API + UI | `src/presentation/api/routes/classes.py`, `src/presentation/api/routes/student_assignments.py`, `frontend/src/features/classes/ClassesPage.tsx` | Vérifier les règles de capacité et l’historique des changements |
| WF03 — Promotion / transfert complet | À valider | Écrans et services d’inscription | Tester les cas de redoublement, transfert, réinscription et conservation historique |
| WF04 — Roster classe/date/période | Présent — API | `src/presentation/api/routes/attendance.py` — GET `/attendance/roster` | Endpoint réservé à ADMIN dans la route inspectée |
| WF04 — Enregistrement présence | Présent — API + UI individuelle | `attendance.py`, `frontend/src/features/attendance/AttendancePage.tsx` | POST actuel traite un élève ; construire un workflow collectif |
| WF04 — Correction présence | Présent — API + UI partielle | `attendance.py`, `AttendancePage.tsx` | Correction avec version attendue ; vérifier motif obligatoire et journal |
| WF04 — Saisie par enseignant | Non identifié dans les routes inspectées | `src/presentation/api/routes/teacher_assignments.py` | Le rôle enseignant dispose d’affectations, mais pas de route de pointage repérée ; ne pas ouvrir sans décision RBAC |
| WF05 — Dossier académique | Présent — API + UI partielle | `src/presentation/api/routes/academic_records.py`, pages de détail élève | Routes de dossier inspectées majoritairement ADMIN ; parcours enseignant non exposé |
| WF05 — Résultats / corrections / historique | Présent — API | `academic_records.py` | Validation, correction versionnée, historique ; UI de bout en bout à valider |
| WF05 — Délibération | Présent — API | `academic_records.py` | Validation ADMIN/DIRECTION ; vérifier règles par cycle avec experts métier |
| WF05 — Préparation et publication bulletins | Présent — API | `src/presentation/api/routes/report_cards.py` | Préparation/publication ADMIN/DIRECTION ; test PDF et cas de correction requis |
| WF05 — Saisie notes par enseignant | Non identifié | `teacher_assignments.py`, `TeacherPortalPage.tsx` | Portail enseignant affiche les affectations ; pas de saisie de notes identifiée |
| WF06 — Frais, paiements et reçus | Présent — API + UI | `src/presentation/api/routes/billing.py`, `frontend/src/features/finance/FinancePage.tsx` | Tester paiements partiels, correction, rapprochement et clôture |
| WF06 — Catalogue de frais | Présent — API + UI partielle | `billing.py`, `frontend/src/features/finance/FeeCatalogPanel.tsx` | Gestion ADMIN/DIRECTION ; confirmer les règles d’application par cycle/classe |
| WF06 — Paiement mobile externe | Non identifié comme intégration fournisseur | `billing.py` | Le paiement interne enregistré n’est pas une preuve de transaction mobile confirmée |
| WF07 — Portail parent / association | Présent — API + UI | `src/presentation/api/routes/parent_portal.py`, `frontend/src/features/parents/ParentPortalPage.tsx` | Consultation enfants et bulletins ; présence/frais/communication à étudier |
| WF07 — Portail élève | Présent — API + UI | `src/presentation/api/routes/student_portal.py`, `StudentPortalPage.tsx` | Profil, périodes, résultats, présence et bulletins ; données non disponibles hors ligne |
| WF08 — Mode hors ligne écriture | Non identifié | Portails et services inspectés | Concevoir stockage local, chiffrement, idempotence, conflit et purge |
| Transversal — RBAC | Présent — backend + miroir frontend | `src/presentation/api/dependencies/auth.py`, `frontend/src/features/auth/permissions.ts` | Produire matrice exhaustive par route et tests négatifs |
| Transversal — Multi-tenant | Présent — backend | `src/presentation/api/dependencies/auth.py` et context tenant | Ajouter tests systématiques cross-tenant pour chaque domaine |
| Transversal — Sauvegarde/restauration | À valider | Infrastructure et scripts à inspecter | Exiger un exercice de restauration documenté |
| Transversal — Aide et onboarding | Présent partiellement / à valider | Pages d’authentification et dashboards | Concevoir aide contextuelle et formation par rôle |

---

## 3. Écarts à forte valeur produit

### E1 — Enseignant sans workflow quotidien complet

Le portail enseignant observé liste les affectations. Les routes de présence inspectées sont limitées à ADMIN, et les routes de saisie/validation de dossiers académiques sont également limitées à ADMIN dans la majorité des opérations inspectées.

**Conséquence :** l’enseignant ne peut pas être considéré comme un utilisateur opérationnel complet d’EduNova sur la base de l’interface actuelle.

**Décision requise :** définir précisément les droits de lecture, saisie, soumission et correction par classe/matière, sans donner des droits globaux.

### E2 — Pointage individuel au lieu du pointage collectif

L’API expose un roster de classe, mais l’écran de présence observé sélectionne un élève et soumet un relevé individuel.

**Conséquence :** la saisie peut demander une répétition importante pour chaque classe.

**Évolution à spécifier :** vue roster, marquage collectif, sauvegarde contrôlée, rapport de conflit et correction auditée.

### E3 — Import des élèves

L’API de création accepte davantage de champs que le formulaire frontend observé. Aucun workflow d’import massif n’a été identifié dans les routes et pages examinées.

**Conséquence :** l’intégration initiale d’une école disposant de centaines d’élèves peut être coûteuse et ralentir la vente.

**Évolution à spécifier :** import CSV/XLSX, correspondance de colonnes, aperçu, détection de doublons, rapport d’erreurs, idempotence et reprise.

### E4 — Portail parent encore limité

L’API et l’interface parent observées permettent la liste des enfants liés, les bulletins et le téléchargement PDF.

**Conséquence :** les attentes autour des absences, frais, annonces et notifications ne sont pas encore démontrées dans le parcours actuel.

**Évolution à spécifier :** ajouter seulement les informations validées et autorisées, en évitant de transformer le portail en tableau de bord surchargé.

### E5 — Continuité réseau

Le portail élève affiche explicitement que les données ne sont pas conservées hors ligne ; aucune stratégie d’écriture hors ligne complète n’a été identifiée.

**Conséquence :** les tâches peuvent être interrompues par les coupures de réseau.

**Évolution à spécifier :** commencer par brouillons locaux limités, puis synchronisation contrôlée et tests de conflit.

---

## 4. Risques de permissions à traiter avant l’élargissement des rôles

1. La présence est actuellement protégée par `require_role("ADMIN")` sur les routes inspectées.
2. La majorité des routes de dossiers académiques et de saisie des résultats inspectées sont également ADMIN-only ; la validation de délibération et des bulletins inclut ADMIN/DIRECTION.
3. La finance utilise `FINANCE_ROLES = ADMIN, DIRECTION, ACCOUNTANT, CASHIER` ; la gestion du catalogue est réservée à ADMIN/DIRECTION.
4. Le frontend reflète certaines permissions, mais ce miroir ne doit jamais être traité comme la protection de sécurité.
5. Les droits d’un enseignant doivent être limités aux affectations actives et au tenant courant.
6. Les tests doivent vérifier les refus, pas seulement les accès autorisés.

**Interdiction de mise en œuvre implicite :** cette matrice n’autorise aucun changement de permission. Une décision métier et une revue sécurité sont nécessaires avant tout changement de RBAC.

---

## 5. Traçabilité des branches de travail

| PR | Contenu | Statut au moment de la rédaction |
|---|---|---|
| #25 | Correctif dépendance FastAPI et audit pip-audit bloquant | Fusionnée sur main |
| #26 | Refonte frontend, navigation, dashboard, icônes SVG et responsive | Ouverte ; CI observée réussie pour le SHA contrôlé |
| #27 | Analyse produit, marché et UX initiale | Ouverte en brouillon |
| #28 | Exigences fonctionnelles V1 et kit de recherche terrain | Ouverte en brouillon |

La refonte UI de la PR #26 n’est pas incluse dans la photographie du code `main` utilisée pour cette matrice tant qu’elle n’est pas fusionnée.

---

## 6. Méthode de maintien de la matrice

Pour chaque exigence :
1. lier un identifiant stable ;
2. pointer vers le cas d’usage métier ;
3. pointer vers la route/API et le composant frontend concernés ;
4. associer des tests positifs et négatifs ;
5. consigner la décision métier qui autorise le comportement ;
6. suivre l’état de livraison ;
7. obtenir l’acceptation d’un utilisateur cible.

Une fonctionnalité ne passe à « terminée » que si API, UI, permissions, erreurs, audit, tests et documentation sont cohérents.

**Statut :** photographie statique initiale. À réviser après tests automatisés et validation avec les écoles pilotes.
