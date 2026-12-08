# EduNova — Backlog produit priorisé V1

> **Statut :** backlog de recommandation issu de l'inspection statique du code, des parcours et des audits documentaires. Les priorités sont proposées, pas ratifiées. Aucun travail applicatif n'est autorisé par ce document.

## 1. Méthode de priorisation

- **P0 — Bloquant :** sécurité, intégrité des données, opérations financières ou parcours indispensables empêchant un pilote sûr.
- **P1 — Avant pilote :** flux métier critiques, autorisations, sauvegarde/restauration, support opérationnel.
- **P2 — Après pilote :** productivité, expérience avancée, automatisation et reporting enrichi.
- **P3 — Plus tard :** différenciation et optimisation non essentielle.

Score indicatif : valeur métier (1–5) + réduction du risque (1–5) + urgence (1–5), rapporté à l'effort (S/M/L). Les scores doivent être réévalués avec des utilisateurs et des métriques.

## 2. Backlog

| ID | Priorité | Initiative | Valeur / risque | Dépendance | Critère d'acceptation |
|---|---|---|---|---|---|
| EN-S01 | P0 | Corriger l'autorisation des endpoints IA pédagogiques | Défaut observé : un enseignant sans TeacherAssignment obtient le feedback IA d'un bulletin du tenant | Décision ratifiée sur le périmètre enseignant ; politique d'accès centralisée | Le test nominal crée une affectation valide ; enseignant non affecté/inactif/hors classe/autre tenant refusé ; ADMIN/DIRECTION validés ; aucun endpoint IA sans contrôle acteur-ressource |
| EN-S02 | P0 | Tests systématiques d'isolation multi-tenant | Prévenir BOLA/IDOR et fuites inter-écoles | Inventaire routes/repos | Tous les endpoints sensibles testés avec IDs tenant A/tenant B |
| EN-S03 | P0 | Auditer les autres endpoints de données pédagogiques accessibles aux enseignants | Éviter les fuites intra-tenant au-delà des fonctions IA | Matrice endpoint × rôle × relation à la ressource | Chaque endpoint TEACHER/PROF prouve l'affectation active requise, ou est restreint à ADMIN/DIRECTION selon la politique ratifiée |
| EN-S04 | P0 | Restreindre la soumission et la liste des contestations de notes par affectation | Le handler accepte TEACHER/PROF sans vérifier l'affectation à l'élève ou à la matière | Décision métier sur le rôle des enseignants dans le workflow de contestation | Un enseignant non affecté ne peut ni soumettre ni lister les litiges d'un élève ; les résultats de liste sont limités à son périmètre
| EN-D01 | P0 | Valider calculs monétaires, devises et contre-écritures | Préserver la confiance financière | Règles comptables ratifiées | Tests Decimal, idempotence, arrondis, corrections, reçus, USD/CDF séparés |
| EN-O01 | P0 | Définir sauvegarde, restauration et RPO/RTO | Continuité d'activité | Choix hébergeur/DB | Restauration documentée et testée sur environnement isolé |
| EN-P01 | P0 | Définir conservation et protection des données des mineurs | Risque juridique et réputationnel | Validation locale compétente | Politique de rétention, accès, export, rectification, clôture et incident |
| EN-A01 | P1 | Simplifier l'identification de l'établissement à la connexion | Réduire friction et erreurs | Décision sécurité/auth | L'utilisateur identifie l'école sans saisir un UUID opaque ; tests multi-tenant |
| EN-A02 | P1 | Parcours complet de gestion des années/inscriptions | Flux fondamental école | Règles transfert/réinscription | Création année, inscription, activation, transfert, clôture et historique testés |
| EN-A03 | P1 | Parcours complet notes/délibération/bulletins | Valeur centrale d'un ERP scolaire | Règles pédagogiques | Préparer, valider, publier, corriger et télécharger avec audit trail |
| EN-A04 | P1 | Interface de gestion des affectations enseignants | Contrôle des périmètres de travail | RBAC et affectations | ADMIN/DIRECTION gèrent ; enseignant voit uniquement ses affectations actives |
| EN-A05 | P1 | Clarifier la gestion des présences en réseau instable | Réduire perte de saisie | Design offline et sécurité locale | Retry sûr, prévention doublon, reprise de formulaire et tests réseau dégradé |
| EN-A06 | P1 | Renforcer onboarding et formation | Réduire abandon et tickets | Recherche terrain | Un nouvel établissement termine les tâches essentielles sans aide excessive |
| EN-A07 | P1 | États UI cohérents et actions de reprise | Réduire blocages opérationnels | Design system PR #26 | Chaque page gère chargement, vide, erreur, succès, retry et permission refusée |
| EN-F01 | P1 | Contrats de réponse minimisés par rôle financier | Réduire exposition de données élèves | Audit des schémas API | ACCOUNTANT/CASHIER reçoivent uniquement les champs nécessaires |
| EN-Q01 | P1 | Tests E2E par persona et scénario de bout en bout | Vérifier les workflows réels | Environnement de test stable | Parcours Admin, Finance, Prof, Parent et Élève passent en CI |
| EN-Q02 | P1 | Observabilité, audit et support | Détecter erreurs et incidents | Politique données/logs | Logs corrélables sans secrets ni données sensibles superflues ; runbook prêt |
| EN-P02 | P2 | Interface de gestion des calendriers académiques | Organisation de l'année scolaire | Règles calendrier | Créer, modifier et consulter les calendriers et périodes sans chevauchement |
| EN-P03 | P2 | Gestion des litiges de notes | Transparence et recours | Politique de contestation | Déposer, examiner, résoudre et tracer les litiges par rôle |
| EN-P04 | P2 | Portail parent enrichi et notifications | Engagement des familles | Canaux et coûts de notification | Parent voit les informations autorisées et les notifications sont consenties |
| EN-P05 | P2 | Résumés IA pédagogiques encadrés | Compréhension des résultats | Politique IA et consentement | Sources explicites, validation humaine, absence de décision automatique |
| EN-P06 | P2 | Rapports et exports administratifs | Pilotage et conformité | Besoins direction | Export filtré tenant, permissions, audit et limites de volume |
| EN-P07 | P2 | Offline progressif | Continuité en connectivité faible | Threat model mobile/local | Cache limité et synchronisation idempotente, aucun stockage sensible non approuvé |
| EN-B01 | P2 | Instrumenter coûts et économie unitaire | Rentabilité par établissement | Modèle coûts V1 | Coûts réels par tenant et marge contributive calculables |
| EN-B02 | P2 | CRM onboarding et support établissement | Réduire coût d'acquisition et de support | Process commercial | Pipeline mesuré de prospect → démo → pilote → client actif |
| EN-M01 | P3 | Application Flutter élève | Accès mobile dédié | APIs bulletins stabilisées | Application testée sur appareils cibles et connectivité réelle |
| EN-M02 | P3 | Consolidation groupe scolaire | Expansion multi-campus | Besoins clients prouvés | Rôles inter-établissements explicites et cloisonnement testé |

## 3. Séquence de livraison recommandée

### Gate 0 — Fondations sûres
- Ratifier les règles d'accès enseignant.
- Corriger SEC-API-001 et SEC-API-007 ; les endpoints IA et contestations doivent appliquer le contrôle acteur-ressource.
- Couvrir les endpoints pédagogiques accessibles aux enseignants par tests positifs/négatifs ; aucun enseignant non affecté ne doit accéder aux données d'un élève.
- Couvrir l'isolation tenant et les accès parent/élève.
- Valider l'intégrité des paiements et des reçus.
- Définir sauvegarde/restauration et données de mineurs.

**Sortie :** aucun risque P0 ouvert sans acceptation formelle documentée.

### Gate 1 — MVP opérationnel
- Authentification simple et sûre.
- Élèves, années, classes, inscriptions.
- Présences.
- Frais, paiements, reçus et rapprochement.
- Support, onboarding et tableau de bord fiable.

**Sortie :** un établissement pilote accomplit ses opérations quotidiennes sans contournement manuel critique.

### Gate 2 — Cycle pédagogique complet
- Affectations enseignants.
- Notes, délibération, bulletin, publication et correction.
- Portails parent et élève.
- Litiges et historique.

**Sortie :** le cycle scolaire est complet, traçable et contrôlé par rôle.

### Gate 3 — Optimisation et différenciation
- Offline progressif, IA pédagogique, notifications, exports enrichis.
- Flutter élève après stabilisation des APIs et preuve de demande.
- Automatisation du support et mesure des coûts.

**Sortie :** amélioration mesurée du temps de traitement, de l'adoption et de la marge par établissement.

## 4. Règles de gouvernance du backlog

- Chaque item doit avoir un responsable, une estimation, une dépendance et une preuve d'acceptation.
- Aucun item de schéma, permission ou contrat API ne passe en implémentation sans décision ratifiée.
- Les changements de migration nécessitent backup, test de migration et plan de restauration.
- Aucun écran n'est déclaré terminé uniquement parce qu'il compile : parcours positif, erreurs, états vides, permissions et petits écrans doivent être vérifiés.
- Les fonctions IA restent assistives ; aucune décision de promotion, sanction ou orientation scolaire ne doit être prise automatiquement.
- Les retours terrain et la fréquence réelle des tâches peuvent modifier l'ordre des priorités.

## 5. Sources internes

- `EDUNOVA_FUNCTIONAL_REQUIREMENTS_V1.md`
- `EDUNOVA_ENDPOINT_SECURITY_AUDIT_V1.md`
- `EDUNOVA_SCREEN_JOURNEY_UX_AUDIT_V1.md`
- `EDUNOVA_DATA_MODEL_AUDIT_V1.md`
- `EDUNOVA_QUALITY_AND_ACCEPTANCE_STRATEGY_V1.md`
- `EDUNOVA_PRODUCT_DECISION_REGISTER_V1.md`
