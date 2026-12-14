# Phase 2 — Audit UX, rôles et expérience utilisateur

Date : 2026-12-14. Inspection du code React/TSX, services frontend, routeurs API et permissions. Pas de test navigateur manuel ; les constats ci-dessous sont des constats statiques.

## Observations UX vérifiées

| ID | Priorité | Constat | Preuve | Effet utilisateur |
|---|---|---|---|---|
| UX-01 | P1 | Le portail parent web n'expose dans l'écran lu que la sélection d'enfant, les bulletins et le téléchargement PDF. Les endpoints API proposent aussi présences et situation financière, mais le composant n'importe pas ces services. | `frontend/src/features/parents/ParentPortalPage.tsx` ; `src/presentation/api/routes/parent_portal.py` | Le parent ne bénéficie pas de toute la valeur déjà disponible côté API. |
| UX-02 | P1 | L'espace enseignant affiche uniquement la liste de ses affectations ; aucun workflow de saisie de notes, présence, devoirs ou cahier de textes n'est visible dans ce composant. | `frontend/src/features/teachers/TeacherPortalPage.tsx` ; `teacher_assignments.py` | L'enseignant doit revenir à la direction/secrétariat pour les opérations pédagogiques. |
| UX-03 | P1 | La page AttendancePage choisit un seul élève et enregistre un relevé à la fois, alors qu'une route de saisie de classe existe. | `frontend/src/features/attendance/AttendancePage.tsx` ; `routes/attendance.py` | Saisie lente pour une classe de 30–60 élèves ; risque de faible adoption. |
| UX-04 | P1 | Le portail famille gère le chargement et les erreurs mais affiche une seule sélection d'enfant et les bulletins ; les autres informations parent sont absentes de l'interface lue. | `ParentPortalPage.tsx` | Vue famille incomplète malgré des endpoints complémentaires. |
| UX-05 | P1 | Les écrans Enrollment gèrent les années et affectations d'élèves ; le workflow API `/enrollments` (inscription, transfert, retrait, diplomation) est distinct. L'écran consulté n'en consomme pas les services. | `EnrollmentsPage.tsx`, `routes/enrollments.py` | Risque de confusion entre inscription administrative et affectation annuelle. |
| UX-06 | P2 | Les libellés affichés dans plusieurs écrans contiennent encore des chaînes sans accents et un vocabulaire technique (« affectation préparée », « relevé ») ; cohérence éditoriale non uniforme. | `AttendancePage.tsx`, `EnrollmentsPage.tsx`, `TeacherPortalPage.tsx` | Impression d'un produit non finalisé et friction de compréhension. |
| UX-07 | P2 | Le portail parent remplace le type de relation parent-enfant par un libellé générique et ignore la valeur reçue. | `ParentPortalPage.tsx`, fonction `relationshipLabel` | Information de parenté perdue ; risque de confusion si plusieurs responsables. |
| UX-08 | P2 | Le téléchargement PDF crée une URL blob et la révoque via timer immédiat ; fonctionnement à tester sur navigateurs mobiles et lecteurs PDF. | `ParentPortalPage.tsx`, `savePdf` | Risque d'incompatibilité à vérifier, non démontré comme bug. |
| UX-09 | P2 | Le service UI d'AttendancePage récupère élèves, classes, années et périodes en parallèle, puis choisit le premier élément comme valeur par défaut. Aucun filtre de liste de classe n'est visible dans le formulaire lu. | `AttendancePage.tsx` | Risque de saisie sur un contexte involontaire ; sélection explicite à renforcer. |
| UX-10 | P2 | La matrice frontend de permissions est un miroir des rôles API ; elle n'est qu'une aide d'affichage, le serveur restant autoritaire. Une divergence de rôles ou de modules peut produire des 403. | `frontend/src/features/auth/permissions.ts`, `dependencies/auth.py` | Nécessite tests de contrat automatiques UI/API. |

## Accessibilité et ergonomie : état non conclu

- [LU] Les composants examinés utilisent quelques titres, labels, `role=alert/status`, libellés de champs et états de chargement.
- [HYPOTHÈSE] L'accessibilité clavier, lecteurs d'écran, contraste, responsive mobile, densité des tableaux et performance sur appareils bas de gamme n'ont pas été vérifiés dans un navigateur.
- [HYPOTHÈSE] Les flows multi-rôles, les longues listes et les états sans données peuvent varier entre features et doivent être audités visuellement.
- Aucun score WCAG ne peut être attribué sans tests automatisés et manuels.

## Recommandations UX ordonnées

1. Construire un portail parent réellement 360° : bulletins, notes, présences, soldes/frais, annonces et contacts, avec un filtre enfant persistant.
2. Faire du portail enseignant un poste de travail quotidien : classes affectées, saisie collective, validation, présence, devoirs et calendrier.
3. Remplacer la saisie individuelle des présences par une feuille de classe rapide avec saisie clavier, actions groupées, justification et sauvegarde différée.
4. Unifier les termes et parcours « inscription », « réinscription », « affectation annuelle », « transfert interne » et « transfert externe ».
5. Ajouter des confirmations/destructives et un historique lisible sur corrections financières, notes, bulletins et transferts.
6. Faire un audit responsive mobile réel avec réseau lent, écran 360 px, clavier Android et impression PDF.
7. Ajouter axe accessibilité : navigation clavier, focus visible, labels, erreurs par champ, contrastes et tests axe/WCAG.
8. Automatiser les tests de contrat des rôles entre `permissions.ts` et les dépendances FastAPI.

## Verdict UX provisoire

Le frontend n'est pas une simple maquette : plusieurs écrans métier sont connectés à des services et testés. Mais les parcours parent et enseignant restent plus minces que les capacités API ou que les attentes d'un ERP scolaire complet. L'effort prioritaire doit porter sur l'efficacité des opérations quotidiennes et non sur une refonte cosmétique isolée.
