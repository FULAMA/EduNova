# Phase 1 — Couverture métier et parcours bout en bout

Date : 2026-12-14
Branche : `audit/edunova-2026-12-14`
Méthode : rapprochement routes API, use cases, dépôts, écrans/services frontend et tests nommés. Niveau 0–4 : 0 absent ; 1 fragmentaire ; 2 utilisable sur un périmètre partiel ; 3 complet sur scénario principal et erreurs ; 4 industrialisé, configurable, observé et prouvé à l'échelle.

## Matrice métier

| Domaine / parcours | API et domaine | UI web | Tests présents | Niveau provisoire | Lacunes à valider |
|---|---|---|---|---:|---|
| Création établissement / tenant | Register establishment, tenant provisioning, membership | Onboarding/login/tenant selection | auth self-service, registration | 2 | parcours d'approbation, doublons, migration initiale et reprise après panne |
| Utilisateurs / rôles | login, refresh, logout, MFA, membership lifecycle | gestion accès partielle / permissions miroir | auth, RBAC, MFA, membership | 2 | invitations, reset mot de passe, journal de session, matrice exhaustive |
| Élèves | CRUD, statut, détection doublons | Students feature et services | students HTTP, CRUD UI | 2 | dossier 360, pièces, responsables, historique, import complet |
| Import élèves | preview + commit, max 2 000 lignes, doublons | à confirmer sur page | student import HTTP | 2 | CSV/XLSX, mapping colonnes, erreurs téléchargeables, transaction globale/partielle, reprise et annulation |
| Classes / matières | classes, options, matières, assignations | classes/catalogues | catalogues HTTP/UI | 2 | filières/cycles configurables, duplication année, contraintes salle |
| Années / calendriers / périodes | création et activation, périodes, calendrier | Enrollment page | school years HTTP | 2 | calendrier officiel RDC paramétrable, vacances, jours fériés |
| Inscriptions / transferts | enroll, external/internal transfer, withdraw, graduate | écran Enrollments semble centré sur affectations d'année ; API Enrollment distincte | enrollments HTTP + lifecycle | 2 | alignement vocabulaire UI/API, transferts entre établissements et conséquences |
| Affectation / passage de classe | draft/active/closed, promotion basée sur délibération validée | Enrollments page | school years assignments HTTP | 2 | promotion en masse, répétition, redoublement, changement de filière |
| Notes / résultats | academic records, matières éligibles, validation/correction versionnée | parcours detail à cartographier | academic record HTTP, workflow | 2 | saisie en masse, barèmes/pondérations, contrôles par professeur, exports |
| Délibérations | prepare, validate/reject avec expected_version et conflit 409 | interface à vérifier | idempotency + multiprocess concurrency | 3* | charge 500+ élèves, reprise, audit des décisions |
| Bulletins | prepare/publish/correct, snapshot hash, PDF | portail parent/élève | report cards HTTP/repository | 2 | modèles conformes par niveau, signature, palmarès, génération de masse |
| Présences | saisie, correction versionnée, stats | AttendancePage | attendance bulk HTTP/UI | 2 | appel/retard par cours, pointage enseignant, notifications, mode hors ligne |
| Finances | charges, catalogue, paiements idempotents, reverse entries, soldes, reçus, impayés, rappels | FinancePage | billing HTTP et UI | 2 | clôture de caisse, rapprochement banque/mobile money, comptabilité, export légal, budget/dépenses |
| Portail parent | enfants, bulletins/PDF, présences, solde via endpoints sécurisés | ParentPortalPage | parent portal HTTP/UI | 2 | devoirs, conduite, communications, notifications, multi-enfants et ergonomie |
| Portail élève | profil, périodes, dossier, présence, bulletins | route et page partiellement vérifiées | student portal HTTP | 2 | devoirs, ressources, emploi du temps, mobile natif |
| Portail enseignant | teacher assignments, rôles PROF/TEACHER | page liste uniquement les affectations | teacher assignment HTTP/UI | 1 | saisie notes/présences, cahier de textes, devoirs, planning, communication |
| Communications | annonces brouillon/publiées/archivées et audiences | écran à confirmer | communications HTTP | 1 | livraison réelle, SMS/email/push, statut, opt-in, retries, modèles, journal |
| IA pédagogique | risque, feedback bulletin, résumé parent | composants IA présents | AI HTTP/UI | 1–2 | fournisseurs en production, coût, consentement, confidentialité, hallucinations et supervision |
| Paramètres école | school profile | écran à confirmer | tests profil / intégration | 2 | paramètres pédagogiques/financiers et modèle multi-campus |
| Audit | lifecycle events, pagination et filtres | UI d'audit non identifiée | tests lifecycle | 2 | export, conservation, alertes, immutabilité renforcée et journal d'accès |
| RH / paie | aucun bounded context opérationnel identifié | aucune feature identifiée | aucun test identifié | 0 | personnel, contrats, congés, paie |
| Emploi du temps / salles | non identifié dans routes/use cases inspectés | non identifié | non identifié | 0 | calendrier classe/enseignant/salle, conflits |
| Bibliothèque / transport / cantine / internat / infirmerie | non identifié | non identifié | non identifié | 0 | modules métiers distincts |
| SaaS commercial | tenant/membership uniquement, plateforme de plans/abonnements non démontrée | aucun back-office opérateur identifié | non identifié | 0 | plans, abonnements, facturation SaaS, quotas, trial, suspension, support |
| Mobile / offline-first | dossier Flutter + conception offline | non audité | non audité | 1 | build, synchronisation, conflits, sécurité locale, publication stores |

* Niveau 3 provisoire pour la délibération uniquement sur les garanties d'idempotence/concurrence décrites par tests spécialisés ; non extrapolable au workflow complet.

## Scénarios clients à dérouler en Phase 3

A. École primaire de 300 élèves : import, classes, notes, bulletins, présence.
B. École secondaire de 1 500 élèves : options, enseignants, périodes, délibérations.
C. Complexe scolaire multi-sites : campus, classes, droits, rapports consolidés.
D. École conventionnée : nomenclature et cycles réglementaires.
E. Direction : validation et publication officielle des bulletins.
F. Secrétariat : inscriptions, réinscriptions, transferts et archives.
G. Comptable : frais, paiements, reçus, correction, caisse et impayés.
H. Caissier : encaissement limité, reçus, clôture et rapprochement.
I. Enseignant : emploi du temps, listes, notes, présences et devoirs.
J. Parent multi-enfants : résultats, présence, factures, messages.
K. Élève : résultats, bulletins, devoirs et consultation faible réseau.
L. Opérateur SaaS : onboarding, abonnement, limites, support et résiliation.

## Conclusion Phase 1

EduNova a un noyau académique, financier et d'identité plus avancé qu'un simple prototype. Toutefois, la présence de routes/use cases n'équivaut pas à une solution scolaire complète : l'enseignant est encore surtout un portail d'affectations, les communications ne démontrent pas la livraison, l'emploi du temps et les services scolaires périphériques sont absents, et l'exploitation commerciale SaaS n'est pas établie. Le niveau global reste donc celui d'un ERP scolaire fonctionnel partiel en consolidation, pas encore d'une plateforme SaaS scolaire commercialement industrialisée.
