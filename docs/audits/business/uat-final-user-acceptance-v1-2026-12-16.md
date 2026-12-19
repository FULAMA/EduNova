# EduNova — Recette utilisateur finale (UAT) v1

Date : 16 décembre 2026  
Branche de référence : `dev/edunova-completion-2026-12-14`  
HEAD observé : `4c95abe63f4f694c122f0b62dbbd9de0d7223b2a`  
Statut : **plan de recette défini — scénarios métier authentifiés non encore exécutés**.

### Précontrôle technique du 16 décembre 2026

- Frontend Vite démarré sur `127.0.0.1:5178` ; les routes SPA de prévisualisation parent, professeur, comptable et caissier répondent HTTP 200. Ce résultat confirme le service du shell frontend, pas le rendu visuel complet ni la fonctionnalité des actions.
- API démarrée sur `127.0.0.1:8031` avec le chemin de base de recette dédié `.local-data/uat-final-20261216.sqlite3` configuré (aucune base métier existante réutilisée) ; `/health` répond HTTP 200 et `/openapi.json` répond HTTP 200.
- Aucun compte de rôle UAT n'a encore été créé et aucun parcours authentifié n'est déclaré PASS. Les scénarios restent `NOT RUN` jusqu'à leur exécution réelle.

### Campagne automatisée complémentaire — 16 décembre 2026

Deux campagnes HTTP d'intégration ont été exécutées sur des clients de test et des bases isolées en mémoire :

| Groupe de suites | Résultat |
|---|---:|
| Authentification, inscriptions, RBAC finance, isolation RH/tenant | 30 PASS |
| Administration, présence, demandes et documents, portails parent/élève, affectations enseignant, emploi du temps, paiements, autorisation et durcissement API | 93 PASS |
| API / backend | **123 PASS / 123** |
| Frontend Vitest | **278 PASS / 278** (60 fichiers de test) |
| **Total automatisé** | **401 PASS / 401** |

Commande API exécutée en deux lots ciblés avec `pytest -q -p no:cacheprovider`. La campagne frontend a été exécutée avec `npm test`. Les deux lots se sont terminés avec le code de sortie 0. Deux avertissements de dépendances apparaissent dans les deux lots : dépréciation de `opentelemetry._logs` et de l'usage de `httpx` avec `starlette.testclient`.

**Interprétation :** ces 123 tests apportent une preuve d'intégration API et de règles métier dans l'environnement automatisé. Ils ne sont pas des tests manuels des écrans par des utilisateurs authentifiés ; ils ne font donc passer aucun scénario UAT du registre de `NOT RUN` à `PASS`.

## 1. Objet et règles de preuve

Cette recette vérifie qu'un utilisateur métier peut terminer ses opérations quotidiennes depuis l'interface, avec le bon périmètre de données et un retour compréhensible. Elle ne remplace ni un audit de sécurité indépendant, ni une validation réglementaire locale, ni un pilote avec des établissements réels.

Un scénario est :
- **PASS** si toutes les étapes aboutissent et si le résultat est vérifié dans l'interface et, pour les opérations sensibles, dans l'état serveur/audit ;
- **FAIL** si une étape échoue, si le résultat est faux ou si une permission est contournée ;
- **BLOCKED** si un prérequis fonctionnel, un compte de test ou une intégration manque ;
- **NOT RUN** tant qu'aucune exécution avec preuve n'a eu lieu.

Une capture d'écran, un test unitaire isolé ou une page de démonstration ne prouvent pas à eux seuls un parcours métier complet. Les portails de prévisualisation utilisant des données simulées et des actions désactivées sont des supports de présentation, pas des preuves UAT.

## 2. Environnement de recette obligatoire

- Utiliser un tenant de test dédié et des comptes fictifs pour chaque rôle.
- Utiliser une base temporaire ou une copie de validation isolée ; ne jamais exécuter la recette sur `edunova.db`, `.local-data/edunova_dev.sqlite3` ou `.local-data/runtime-validation.sqlite3`.
- Ne pas envoyer d'e-mail/SMS réel, ne pas déclencher de paiement réel, ne pas publier de bulletin réel et ne pas inviter de personne externe.
- Créer au minimum deux établissements de test (A et B), deux familles, deux classes, deux enseignants, deux caissiers et des comptes administratifs distincts.
- Utiliser des données fictives clairement identifiées : élèves TEST-*, reçus UAT-*, transactions UAT-*.
- Exécuter chaque scénario avec le compte du rôle testé ; ne pas simuler un rôle en modifiant seulement le frontend.
- Conserver pour chaque exécution : ID scénario, compte/role, tenant, date, étapes, résultat, capture/trace expurgée et anomalie liée.
- Tester CDF et USD séparément. Ne jamais agréger les deux monnaies sans taux, date et opération de conversion explicites.

## 3. Règles transversales de sortie

| Contrôle | Critère d'acceptation |
|---|---|
| Isolation tenant | Un compte du tenant A ne peut ni lire, ni rechercher, ni modifier une ressource du tenant B, même avec un identifiant connu. |
| Autorisation | L'interface masque les actions interdites et l'API les refuse également ; un appel direct ne contourne jamais le backend. |
| Traçabilité | Toute validation, correction, décision ou contre-écriture sensible conserve acteur, date, motif si requis et référence de l'opération. |
| Idempotence | Un double clic, une relance réseau ou un rejeu de requête ne crée pas deux inscriptions, paiements, reçus, décisions ou rapprochements. |
| Erreurs | Le message indique le problème et l'action de récupération sans exposer stack trace, SQL, jeton ou données d'un autre utilisateur. |
| États | Chargement, vide, erreur, succès et conflit sont distincts ; aucune liste vide ne doit être présentée comme un succès si le chargement a échoué. |
| Accessibilité | Parcours clavier utilisable, focus visible, libellés explicites, contrastes lisibles et erreurs associées aux champs. |
| Responsive | Aucun bouton essentiel hors écran, tableau inutilisable ou formulaire tronqué à 360 px ; les opérations critiques restent réalisables. |
| Connectivité | Une interruption réseau ne doit pas produire de confirmation mensongère ; une reprise ne doit pas dupliquer l'opération. |

## 4. Scénarios par rôle

### A. ADMIN — configuration, sécurité et gouvernance

| ID | Prio | Parcours à exécuter | Résultat attendu |
|---|---|---|---|
| ADM-01 | P0 | Se connecter, vérifier le tenant courant et ouvrir le tableau de bord. | L'établissement et l'année active sont clairement identifiés ; les indicateurs correspondent au tenant. |
| ADM-02 | P0 | Configurer un établissement neuf : année, périodes, cycles, classes, options et matières via l'interface. | Configuration terminée sans SQL manuel ; erreurs de dépendance expliquées ; aucune donnée d'un autre tenant visible. |
| ADM-03 | P0 | Créer puis modifier une classe et associer une option/matière autorisée. | Les changements persistent et sont reflétés dans les parcours dépendants ; les doublons sont refusés proprement. |
| ADM-04 | P0 | Inviter un membre du personnel avec un rôle autorisé, accepter l'invitation avec le compte correspondant, puis tenter le rejeu. | Acceptation unique ; adresse et rôle vérifiés ; jeton non réutilisable ; refus du rejeu et de l'adresse différente. |
| ADM-05 | P0 | Tenter une action interdite sur une ressource d'un autre tenant via l'interface puis l'API. | Refus côté serveur sans fuite d'existence ou de données. |
| ADM-06 | P1 | Consulter les journaux et l'historique d'une opération administrative sensible. | Acteur, horodatage, ressource, résultat et motif disponible sont cohérents et lisibles. |
| ADM-07 | P1 | Rechercher un élève, un reçu, un membre du personnel et une demande administrative. | Les résultats sont pertinents, tenant-scoped et limités aux permissions du compte. |

### B. DIRECTION — pilotage et décisions

| ID | Prio | Parcours à exécuter | Résultat attendu |
|---|---|---|---|
| DIR-01 | P0 | Ouvrir le tableau de bord et identifier les tâches urgentes de l'établissement. | Les priorités sont compréhensibles, datées et reliées à une action ; aucune métrique inventée. |
| DIR-02 | P0 | Examiner une demande administrative, l'affecter à un agent, suivre son statut et contrôler sa clôture. | L'agent responsable, l'échéance si renseignée et l'historique sont visibles ; clôture soumise aux règles métier. |
| DIR-03 | P0 | Examiner les absences et exceptions de présence. | La direction distingue absence, retard, correction et conflit de synchronisation ; l'origine de la donnée est visible. |
| DIR-04 | P1 | Consulter les indicateurs financiers et une anomalie signalée. | Les prévisions sont qualifiées comme estimations ; les anomalies sont des alertes à vérifier, jamais des accusations ou corrections automatiques. |
| DIR-05 | P1 | Préparer un rapport de direction sur une période. | Période, tenant, devise et filtres explicites ; totaux réconciliables avec les écrans sources. |
| DIR-06 | P1 | Demander une synthèse au copilote IA sur les retards, impayés ou résultats. | La synthèse cite les données disponibles, signale les limites et propose des actions ; aucune mutation sensible sans validation humaine. |

### C. CAISSIER — encaissement au guichet

| ID | Prio | Parcours à exécuter | Résultat attendu |
|---|---|---|---|
| CAI-01 | P0 | Se connecter avec le rôle CASHIER et rechercher un élève par matricule/nom. | Le dossier financier du bon élève s'affiche ; les données hors tenant sont inaccessibles. |
| CAI-02 | P0 | Vérifier les frais dus, échéances et paiements déjà enregistrés. | Montant dû, payé et solde restant sont distincts ; CDF et USD ne sont jamais mélangés. |
| CAI-03 | P0 | Enregistrer un paiement partiel en CDF puis consulter le solde. | Paiement confirmé une seule fois ; solde exact ; référence et horodatage conservés. |
| CAI-04 | P0 | Enregistrer un paiement en USD sur un frais USD. | Devise cohérente ; aucune conversion implicite ; reçu et solde dans la bonne devise. |
| CAI-05 | P0 | Générer, ouvrir et imprimer/télécharger le reçu. | Reçu lisible avec école, numéro unique, élève, payeur, date, lignes, devise, montant, mode et référence. |
| CAI-06 | P0 | Double-cliquer/confirmer deux fois ou simuler une réponse réseau interrompue puis reprendre. | Une seule écriture financière ; état final vérifiable ; aucune confirmation trompeuse. |
| CAI-07 | P1 | Consulter l'historique de ses opérations et tenter une annulation non autorisée. | Historique limité aux permissions ; annulation refusée ou traitée par contre-écriture autorisée et auditée. |
| CAI-08 | P1 | Ouvrir/clôturer une caisse et rapprocher le montant théorique du montant physique. | **BLOCKED tant que le véritable cycle d'ouverture/clôture de caisse n'est pas exposé et validé dans l'UI.** Aucun écran de paiement générique ne vaut clôture de caisse. |

### D. COMPTABLE — contrôle, rapprochement et reporting

| ID | Prio | Parcours à exécuter | Résultat attendu |
|---|---|---|---|
| CPT-01 | P0 | Consulter les frais, paiements, créances et soldes par période/classe. | Totaux cohérents, filtrables et ventilés par devise ; paiements partiels correctement pris en compte. |
| CPT-02 | P0 | Examiner un paiement annulé/corrigé par contre-écriture. | Écriture initiale conservée ; contre-écriture liée ; solde recalculé sans effacement silencieux. |
| CPT-03 | P1 | Importer un relevé CSV de test et examiner les correspondances proposées. | Correspondances exactes, approchées, ambiguës et sans correspondance distinguées ; aucune écriture bancaire supposée. |
| CPT-04 | P1 | Rejouer le même fichier de relevé puis tenter un double rapprochement. | Hash/idempotence bloque le doublon ; rapprochement existant préservé. |
| CPT-05 | P1 | Exporter les créances et rapprocher les totaux avec l'écran. | Export tenant-scoped, autorisé, période/devise explicites et totaux identiques. |
| CPT-06 | P1 | Tenter d'accéder à une fonction réservée ADMIN/DIRECTION. | Refus côté backend, même par URL ou appel direct. |
| CPT-07 | P1 | Examiner les alertes de surpaiement, incohérence de devise et reçu manquant. | Alertes expliquées, sans correction automatique ni qualification de fraude. |

### E. SECRÉTARIAT / AGENT — demandes et dossiers administratifs

| ID | Prio | Parcours à exécuter | Résultat attendu |
|---|---|---|---|
| SEC-01 | P0 | Ouvrir la boîte centrale et filtrer les demandes par statut, type, période et recherche. | Liste paginée cohérente ; compteurs clairement limités à leur périmètre ; aucun résultat d'un autre tenant. |
| SEC-02 | P0 | Affecter une demande à un agent actif puis consulter « Mes tâches ». | La tâche apparaît uniquement chez l'agent concerné et chez les rôles de supervision autorisés. |
| SEC-03 | P0 | Passer une tâche de OPEN à IN_PROGRESS puis COMPLETED. | Transitions valides uniquement ; clôture impossible tant que la demande source n'est pas dans un état terminal autorisé. |
| SEC-04 | P0 | Refuser une demande avec motif puis vérifier la notification au demandeur. | Motif obligatoire et conservé ; notification interne visible au bon destinataire. |
| SEC-05 | P0 | Approuver puis émettre un document officiel. | PDF généré une fois, téléchargeable par le demandeur autorisé ; émission et audit persistés. |
| SEC-06 | P1 | Traiter un dossier incomplet et demander les pièces manquantes. | L'état et les pièces attendues sont explicites ; pas de validation implicite d'un dossier incomplet. |
| SEC-07 | P1 | Ouvrir une notification d'affectation puis la marquer comme lue. | Seul le destinataire peut lire/modifier son état ; l'état de lecture persiste. |
| SEC-08 | P1 | Rechercher un dossier par matricule et consulter sa chronologie. | Identité vérifiée ; chronologie ordonnée et limitée au périmètre autorisé. |

### F. PARENT — suivi de la scolarité familiale

| ID | Prio | Parcours à exécuter | Résultat attendu |
|---|---|---|---|
| PAR-01 | P0 | Se connecter et sélectionner chacun des enfants liés. | Seuls les enfants légalement liés au compte apparaissent ; changement d'enfant actualise toutes les données. |
| PAR-02 | P0 | Consulter le bulletin publié et télécharger le PDF. | Seuls les bulletins publiés et autorisés sont visibles ; document lisible et correctement identifié. |
| PAR-03 | P0 | Soumettre une demande de document et suivre son statut. | Demande créée une seule fois ; statut et décisions visibles ; téléchargement disponible après émission. |
| PAR-04 | P1 | Consulter absences, retards et présences de l'enfant. | Historique daté et exact ; aucune donnée d'un autre élève ; corrections identifiées. |
| PAR-05 | P1 | Consulter frais, paiements et solde restant. | Données à jour, ventilées par devise et explicables ; aucune possibilité d'effectuer un paiement réel non intégré. |
| PAR-06 | P1 | Lire une annonce/notification de l'établissement. | Audience correcte ; statut lu/non lu persistant ; aucun message d'une autre école. |
| PAR-07 | P1 | Consulter le résumé IA du bulletin et comparer avec le bulletin officiel. | Résumé fidèle, signalé comme assistance IA et jamais substitué au document officiel. |

### G. ENSEIGNANT — travail pédagogique quotidien

| ID | Prio | Parcours à exécuter | Résultat attendu |
|---|---|---|---|
| ENS-01 | P0 | Se connecter et consulter ses classes, matières et élèves affectés. | Uniquement les affectations actives ; aucun accès à une classe ou matière non attribuée. |
| ENS-02 | P0 | Ouvrir le roster d'une classe et rechercher un élève. | Liste complète et à jour ; identité et matricule visibles ; aucun élève hors affectation. |
| ENS-03 | P0 | Démarrer et enregistrer l'appel collectif selon la politique de l'établissement. | Les rôles autorisés à démarrer/valider sont respectés ; chaque statut est enregistré avec date et acteur. |
| ENS-04 | P0 | Corriger une présence déjà enregistrée. | Correction autorisée selon politique, motivée et historisée ; pas d'écrasement silencieux. |
| ENS-05 | P0 | Saisir des notes pour plusieurs élèves puis soumettre. | Bornes et matière/période vérifiées ; seules les classes affectées sont accessibles ; résultat de chaque ligne explicite. |
| ENS-06 | P0 | Simuler une erreur au milieu d'une saisie en lot. | Succès partiels clairement identifiés ; possibilité de reprendre sans doublon ni perte silencieuse. |
| ENS-07 | P1 | Consulter emploi du temps et prochaines séances. | Dates, heures, salle, classe et noms lisibles ; conflits signalés. |
| ENS-08 | P1 | Consulter les élèves à risque et recommandations IA. | Signaux explicables, prudents et traçables ; aucune décision automatique de sanction, exclusion ou note. |

### H. ÉLÈVE — autonomie et consultation

| ID | Prio | Parcours à exécuter | Résultat attendu |
|---|---|---|---|
| ELE-01 | P0 | Se connecter et consulter son profil et ses résultats. | L'élève ne voit que ses propres données ; résultats clairement associés à période/matière. |
| ELE-02 | P0 | Consulter les bulletins publiés et télécharger un PDF. | Aucun bulletin non publié ; document correct et accessible. |
| ELE-03 | P1 | Consulter ses présences et absences. | Dates et statuts cohérents ; aucune donnée d'un camarade. |
| ELE-04 | P1 | Consulter devoirs, échéances et emploi du temps. | **BLOCKED si ces fonctions ne sont pas encore exposées dans le portail élève réel.** |
| ELE-05 | P1 | Soumettre une demande de document autorisée et suivre son traitement. | Demande liée à son identité ; statut et document émis accessibles selon politique. |

## 5. Scénarios transversaux de sécurité et de résilience

| ID | Prio | Test | Résultat attendu |
|---|---|---|---|
| SEC-X01 | P0 | Remplacer un ID d'élève, de reçu ou de demande par un ID du tenant B. | 403/404 contrôlé ; aucune donnée révélée ou modifiée. |
| SEC-X02 | P0 | Appeler directement une route API interdite au rôle courant. | Refus backend systématique. |
| SEC-X03 | P0 | Réutiliser un jeton d'invitation expiré, révoqué ou déjà consommé. | Refus sans création de membership supplémentaire. |
| SEC-X04 | P0 | Soumettre un montant négatif, nul, trop grand ou une devise inconnue. | Validation métier avant écriture ; aucune 500 ni mutation partielle. |
| SEC-X05 | P0 | Rejouer une opération financière après timeout. | Idempotence ; pas de double débit/crédit. |
| SEC-X06 | P1 | Ouvrir EduNova sur écran 360 px et clavier uniquement. | Parcours critique utilisable sans action inaccessible ni perte de focus. |
| SEC-X07 | P1 | Perdre le réseau pendant l'appel puis revenir en ligne. | Les pointages en attente sont synchronisés ou placés en conflit ; aucune écriture silencieuse. |
| SEC-X08 | P1 | Se déconnecter volontairement sur appareil partagé. | Données locales chiffrées effacées conformément au comportement documenté ; session invalidée. |
| SEC-X09 | P1 | Tester une session expirée pendant un formulaire. | L'utilisateur est informé ; aucune opération non confirmée n'est présentée comme enregistrée. |
| SEC-X10 | P1 | Examiner console, réseau et erreurs UI durant les parcours. | Aucune fuite de jeton/donnée personnelle ; erreurs API traitées ; pas de requêtes répétées incontrôlées. |

## 6. Écarts connus à ne pas masquer pendant la recette

Les éléments suivants sont des limites documentées ou des risques à vérifier ; ils ne doivent pas être considérés comme livrés sans preuve d'un parcours réel :

1. La prévisualisation des portails utilise des données de démonstration et des actions désactivées : elle ne valide pas l'usage authentifié.
2. Le caissier partage encore une partie de l'expérience Finance avec le comptable ; un véritable poste de caisse avec ouverture, clôture, fond initial et rapprochement physique doit être prouvé séparément.
3. Les intégrations Orange Money, M-Pesa, Airtel Money et Africell Money ne sont pas des paiements réels vérifiés.
4. Le hors ligne métier est limité au pointage des présences ; finances, RH, secrétariat et notes nécessitent le réseau.
5. Le portail parent doit être vérifié pour la présence, les finances et les communications, pas uniquement pour les bulletins et demandes de documents.
6. Le portail enseignant doit être vérifié pour l'appel et la saisie en lot ; les permissions de démarrage et validation de l'appel doivent suivre la politique de l'école.
7. Les notifications internes ne prouvent pas l'envoi d'e-mails, SMS ou notifications push externes.
8. La présence de routes backend ne prouve pas que le parcours correspondant est accessible, compréhensible et complet dans l'interface.

## 7. Barème de décision

- **Go pilote contrôlé :** tous les scénarios P0 passent ; aucun défaut critique de sécurité ou de données ; les limites P1 restantes sont acceptées par écrit par l'établissement pilote ; sauvegarde/restauration, support et formation sont prêts.
- **No-Go :** un P0 échoue, une fuite inter-tenant est observée, une opération financière peut être dupliquée, un document officiel est incorrect, ou un rôle peut agir hors de ses permissions.
- **Pas de lancement commercial généralisé :** tant que des utilisateurs réels de plusieurs établissements n'ont pas validé les processus, les appareils modestes, la connectivité et les règles scolaires locales.

## 8. Registre de résultats à remplir

| ID scénario | Exécuté le | Rôle / tenant | Statut | Preuve | Ticket / anomalie |
|---|---|---|---|---|---|
| ADM-01 | — | — | NOT RUN | — | — |
| CAI-01 | — | — | NOT RUN | — | — |
| CPT-01 | — | — | NOT RUN | — | — |
| SEC-01 | — | — | NOT RUN | — | — |
| PAR-01 | — | — | NOT RUN | — | — |
| ENS-01 | — | — | NOT RUN | — | — |
| ELE-01 | — | — | NOT RUN | — | — |
| SEC-X01 | — | — | NOT RUN | — | — |

## 9. Décision de départ

La recette ne doit pas être déclarée réussie sur la base des tests unitaires/frontend existants. Ceux-ci constituent une preuve technique utile, mais la prochaine étape est l'exécution authentifiée des parcours P0 sur environnement isolé, en commençant par ADMIN/DIRECTION puis CAISSIER et COMPTABLE.

**Statut initial : UAT définie, exécution réelle à faire. Aucun rôle n'est déclaré accepté à ce stade.**
