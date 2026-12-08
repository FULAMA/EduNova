# EduNova — Audit des parcours écran par écran et UX V1

> **Statut :** inspection statique du frontend sur `main` au commit `0cfcaeb20b028250d8d6626fbcee333ca72c070c`.  
> **Limite :** pas de session utilisateur réelle, pas de test sur appareil bas débit, pas d'entretien ni d'observation terrain. Les constats décrivent le code et les routes visibles, pas une validation ergonomique auprès d'écoles.

## 1. Périmètre observé

Le routeur `frontend/src/app/router/routes.tsx` expose les écrans suivants :
- Authentification : `/login`, `/register`, `/login/select-tenant`, `/login/2fa`.
- Espace protégé : `/app`, `/app/students`, `/app/students/:studentId`, `/app/academic-catalogues`, `/app/classes`, `/app/enrollments`, `/app/attendance`, `/app/finance`, `/app/parent-portal`, `/app/student-portal`, `/app/teacher-portal`.
- `/preview` est conditionnel à un build de développement.

Les routes backend ne signifient pas automatiquement que le parcours frontend est disponible. Plusieurs fonctions backend — calendrier, affectations enseignants, litiges de notes, publication/correction de bulletins, profil d'établissement et IA pédagogique — ne disposent pas d'une route écran dédiée dans ce routeur.

## 2. Parcours par persona

### A. Administrateur / Direction

| Étape | Écran observé | Action attendue | État / friction à vérifier |
|---|---|---|---|
| Accès | Connexion | Saisir email, mot de passe et identifiant UUID d'établissement | L'identifiant UUID manuel est une friction forte ; prévoir une découverte d'établissement contrôlée (code court, domaine ou lien d'invitation) sans exposer l'existence des comptes |
| Inscription | Créer un établissement | Saisir établissement, administrateur, email, mot de passe et confirmation | Vérifier l'explication des exigences de mot de passe, les erreurs serveur, la prévention des doublons et le retour après création |
| Sélection tenant | Choisir un établissement | Sélectionner le contexte après authentification | Vérifier les noms/repères d'établissement, l'état sans établissement et l'expiration du jeton de sélection |
| 2FA | Vérification | Saisir un code à six chiffres | Prévoir récupération contrôlée, explication de l'expiration, erreurs de code et prévention des essais répétitifs |
| Pilotage | Tableau de bord | Comprendre les indicateurs et accéder aux tâches | Le code distingue chargement, erreur et état vide ; les chiffres doivent toujours afficher période, source et date de mise à jour |
| Élèves | Liste et détail | Rechercher, créer, consulter et modifier un dossier | Vérifier filtres, pagination, doublons, confirmation d'actions, historique et affichage mobile |
| Année / inscriptions | Années et inscriptions | Créer une année, préparer puis activer/annuler/clôturer une affectation, promouvoir | Workflow riche ; expliciter les statuts et les conséquences irréversibles avant confirmation |
| Classes / matières | Classes et catalogues | Créer/consulter les classes, associer les matières et coefficients | Prévenir les doublons et expliquer les prérequis manquants (année, classe, matière) |
| Présences | Présences et absences | Enregistrer, consulter et corriger un relevé | Le formulaire dépend de l'élève, classe, année et période ; guider la sélection dans cet ordre et éviter la perte d'un relevé en cas de réseau instable |
| Finance | Frais, paiements et reçus | Créer des frais, enregistrer un paiement, consulter l'historique et corriger | Les devises USD et CDF sont affichées séparément ; rendre très visible la devise, le solde, l'identifiant du reçu et la justification de correction |
| Fin de cycle | Bulletins / délibération | Préparer, valider, publier et corriger les bulletins | API présente mais pas de parcours dédié visible dans le routeur ; écart fonctionnel frontend à traiter avant pilote |

### B. Enseignant

| Étape | Écran observé | Action attendue | État / friction à vérifier |
|---|---|---|---|
| Accès | Connexion + tenant + 2FA éventuel | Entrer dans l'espace | Parcours identique aux autres rôles ; envisager un contexte mémorisé sûr |
| Affectations | Espace enseignant | Voir ses affectations actives | L'écran affiche chargement, erreur/réessai et absence d'affectation |
| Travail pédagogique | Notes, présence, feedback IA | Saisir/consulter les données autorisées | Pas de route UI dédiée visible pour saisie des notes ou consultation des bulletins enseignants ; APIs présentes à confirmer avec le besoin métier |

**Risque d'alignement :** l'API IA autorise les rôles PROF/TEACHER sur des ressources du tenant ; voir `EDUNOVA_ENDPOINT_SECURITY_AUDIT_V1.md` (SEC-API-001). Le parcours enseignant doit rendre le périmètre d'accès explicite et cohérent avec les affectations.

### C. Parent

| Étape | Écran observé | Action attendue | État / friction à vérifier |
|---|---|---|---|
| Accès | Connexion | Accéder à son espace | Éviter le jargon tenant/UUID |
| Enfants liés | Portail famille | Voir uniquement les enfants associés | L'écran prévoit chargement, erreur et absence d'enfant lié |
| Bulletins | Bulletins officiels | Consulter et télécharger un PDF | L'écran prévoit chargement, erreur et aucun bulletin publié |
| Compréhension | Résumé pédagogique IA | Comprendre le bulletin et les conseils | Endpoint API présent, mais pas de fonction visible dans le composant parent inspecté ; confirmer le périmètre produit |

### D. Élève

| Étape | Écran observé | Action attendue | État / friction à vérifier |
|---|---|---|---|
| Accès | Connexion | Ouvrir son espace | Lien du compte élève requis côté backend |
| Profil / résultats | Portail élève | Voir son profil, ses périodes, résultats et présences | Route écran présente ; valider le vocabulaire adapté à l'âge et les états sans données |
| Bulletins | Liste et PDF | Consulter uniquement ses bulletins publiés | API présente ; route frontend de détail bulletin non déclarée dans le routeur global inspecté |

## 3. État UX observé dans les composants

| Écran | États explicitement visibles dans le code | Éléments à vérifier sur le terrain |
|---|---|---|
| Connexion | erreurs de champs, message global, soumission désactivée | récupération de compte, erreurs réseau, clavier mobile, aide à l'identifiant établissement |
| Inscription | validation des champs, erreurs et état de soumission | explication des règles, reprise après interruption, confirmation d'inscription |
| Sélection tenant | erreur, sélection obligatoire, soumission désactivée | libellés non ambigus, plusieurs établissements, expiration de session |
| 2FA | code 6 chiffres, erreurs, limites de tentatives | accessibilité du champ, méthode de récupération, horloge décalée |
| Dashboard | chargement, erreur, retry, états vides | fraîcheur des chiffres, densité, priorisation des alertes, compréhension des indicateurs |
| Présences | chargement, erreur, retry, statistiques, historique vide | mode dégradé réseau, confirmation et annulation de correction, saisie en masse |
| Finance | chargement élèves/dossier, erreur, états vides, téléchargement, dialogue de correction | prévention double paiement, reçu, justification, rapprochement et audit |
| Inscriptions | chargement, erreurs 400/401/403/409, ressources manquantes, brouillons | reprise après erreur, statuts, conflits de promotion, confirmation des changements |
| Classes | chargement, erreur, retry, liste vide, validation formulaire | filtres/recherche, compréhension des coefficients, permissions UI |
| Parent | chargement, erreur, aucun enfant, aucun bulletin, téléchargement | lisibilité sur petit écran, multi-enfants, notifications de publication |
| Enseignant | chargement, erreur, retry, aucune affectation | action suivante claire, affichage des affectations multiples |

## 4. Écarts fonctionnels visibles entre API et navigation

Le routeur expose actuellement un sous-ensemble du backend. À rapprocher de la matrice fonctionnelle avant de considérer ces capacités comme livrées :

| Capacité backend observée | Famille de routes | Route écran frontend dédiée visible |
|---|---|---|
| Calendriers académiques | `/academic-calendars` | Non |
| Affectations enseignants | `/teacher-assignments`, `/teacher/assignments` | Espace enseignant lecture d'affectations seulement ; gestion admin non visible |
| Saisie / validation / historique des notes | `/academic-records` | Non identifiée comme parcours dédié dans le routeur |
| Litiges de notes | `/academic/disputes` | Non |
| Préparation / publication / correction de bulletins | `/report-cards` | Non |
| Profil établissement | `/school-profile` | Non |
| Fonctions IA pédagogiques | `/ai/*` | Non identifiée dans les routes écran dédiées |
| Catalogue académique | `/academic-catalogues` | Oui |
| Présences | `/attendance` | Oui |
| Finances | `/billing` | Oui |
| Portail parent / élève | `/parent-portal`, `/student-portal` | Oui |
| Inscriptions / classes / élèves | routes correspondantes | Oui |

Cet écart ne prouve pas que toutes les fonctionnalités manquantes sont requises dans la première version. Il impose de décider explicitement ce qui est dans le MVP et ce qui reste API interne / phase ultérieure.

## 5. Recommandations UX prioritaires

### P1 — Réduire la friction d'accès
- Remplacer à terme la saisie manuelle d'un UUID d'établissement par un identifiant court ou un lien d'invitation sécurisé.
- Garder un choix explicite si un compte appartient à plusieurs établissements.
- Afficher clairement le rôle et l'établissement actifs après connexion.

### P1 — Sécuriser les opérations financières et académiques
- Confirmation explicite pour correction de paiement, clôture, promotion, publication et correction de bulletin.
- Montrer l'impact avant confirmation : ancien état, nouvel état, montant/devise, période, élève.
- Journaliser l'acteur, la date, le motif et la version du document.

### P1 — Rendre les workflows guidés
- Inscriptions : année → élève → classe → brouillon → validation/activation.
- Présences : classe → période → élève → date → statut → confirmation.
- Finance : élève → frais dus → paiement → reçu → historique.
- Bulletins : période → contrôle des données → préparation → validation → publication.

### P2 — Résilience réseau et appareils modestes
- Mesurer poids JS/CSS, temps de chargement sur téléphone Android d'entrée de gamme et réseau 2G/3G variable.
- Préserver les saisies non sensibles en cours de formulaire ; ne jamais mettre en cache localement des notes, bulletins ou données financières sans modèle de sécurité validé.
- Prévoir retry idempotent, feedback de synchronisation et protection contre double soumission.

### P2 — Accessibilité et lisibilité
- Vérifier contraste, focus clavier, libellés, ordre de tabulation, annonces de statut, zoom et taille tactile.
- Limiter les tableaux très larges sur mobile ; proposer une vue carte/liste ou colonnes prioritaires.
- Employer un français simple, cohérent et sans jargon technique ; préparer une stratégie de localisation si nécessaire.

### P2 — États vides actionnables
Chaque état vide doit expliquer pourquoi il est vide et quelle action autorisée débloque la situation, sans exposer d'informations d'autres utilisateurs.

## 6. Protocole de validation terrain

Ne pas déclarer l'UX validée avant des tests avec au minimum :
- 2 administrateurs/directions ;
- 2 enseignants ;
- 2 parents ;
- 2 élèves (avec consentement et cadre de protection adapté aux mineurs) ;
- 1 comptable ou caissier.

Scénarios à observer :
1. Créer un établissement et ouvrir une session.
2. Ajouter un élève et l'inscrire dans une classe.
3. Créer une année et gérer une affectation.
4. Enregistrer puis corriger une présence.
5. Créer un frais, enregistrer un paiement et retrouver le reçu.
6. Consulter un bulletin comme parent puis comme élève.
7. Enseignant : retrouver ses affectations et tenter un accès hors périmètre.
8. Reprendre un formulaire après coupure réseau.

Mesures : taux de réussite sans aide, temps par tâche, erreurs, abandons, demandes d'assistance, compréhension des libellés et confiance dans les données. Filmer/enregistrer uniquement avec consentement explicite et sans données réelles d'élèves.

## 7. Limites

- Les composants et tests unitaires ont été inspectés, pas exécutés dans un environnement de navigation réel pendant cet audit.
- La PR UI/UX #26 est une branche distincte ; cet audit décrit la navigation et les parcours fonctionnels de `main`, pas un rendu visuel validé sur capture.
- Aucun test utilisateur, audit d'accessibilité WCAG complet, test de performance mobile ou validation locale RDC n'est revendiqué.
- Les priorités proposées sont des recommandations à ratifier, non des exigences métier approuvées.

## 8. Références de code inspectées

- `frontend/src/app/router/routes.tsx` et `frontend/src/app/router/routes.test.tsx`
- `frontend/src/features/auth/pages/LoginPage.tsx`
- `frontend/src/features/auth/pages/RegisterEstablishmentPage.tsx`
- `frontend/src/features/auth/pages/TenantSelectionPage.tsx`
- `frontend/src/features/auth/pages/TwoFactorPage.tsx`
- `frontend/src/features/dashboard/pages/DashboardPage.tsx`
- `frontend/src/features/enrollments/EnrollmentsPage.tsx`
- `frontend/src/features/classes/ClassesPage.tsx`
- `frontend/src/features/attendance/AttendancePage.tsx`
- `frontend/src/features/finance/FinancePage.tsx`
- `frontend/src/features/parents/ParentPortalPage.tsx`
- `frontend/src/features/teachers/TeacherPortalPage.tsx`
