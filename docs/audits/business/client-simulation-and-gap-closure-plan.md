# EduNova — Audit client simulé et plan consolidé de fermeture des écarts

Date : 2026-12-14  
Branche de référence : `dev/edunova-completion-2026-12-14`  
HEAD observé : `4c95abe` — `feat(timetable): add tenant-scoped scheduling and conflict-safe publishing`  
Périmètre : inspection du code et des parcours frontend/API, complétée par une simulation de l'usage quotidien d'un établissement scolaire en RDC.

> **Nature du rapport.** Il s'agit d'un audit documentaire et d'une simulation de client métier, pas d'une recette terrain, d'entretiens utilisateurs, d'un audit de sécurité indépendant ni d'une certification de production. Les scores ci-dessous sont des appréciations qualitatives, pas des mesures statistiques.

## 1. Verdict exécutif

EduNova possède une fondation technique sérieuse : architecture modulaire, isolation multi-tenant, contrôle d'accès côté serveur, traçabilité de plusieurs opérations sensibles, gestion financière avec contre-passations, portails élève/parent et première version du module d'emploi du temps.

Mais un établissement ne peut pas encore accomplir de bout en bout, depuis l'interface, plusieurs opérations quotidiennes essentielles. Le principal problème n'est donc pas l'absence de code métier partout : c'est le décalage entre les capacités backend déjà présentes et les parcours réellement utilisables par les secrétaires, enseignants, directions et parents.

**Verdict produit :** fondation prometteuse, mais produit non prêt pour un déploiement commercial généralisé. Un pilote limité ne devrait être envisagé qu'après fermeture des parcours P0, tests E2E sur environnement isolé, validation des règles métier avec un établissement réel et vérification opérationnelle.

### Appréciation qualitative

| Domaine | Appréciation /10 | Motif principal |
|---|---:|---|
| Architecture et séparation des responsabilités | 8,5 | Fondation modulaire et contrats métier solides |
| Sécurité et contrôle d'accès | 7,5 | Protections présentes ; audit indépendant et couverture exhaustive encore nécessaires |
| Finance et encaissements | 6,5 | Flux backend robuste, mais reçus et opérations de caisse à professionnaliser |
| Gestion des élèves | 6,0 | Création et cycle de vie backend ; parcours d'admission incomplet dans l'UI |
| Gestion académique | 5,5 | Années, périodes, matières et résultats ; configuration des classes/options incomplète |
| Expérience Direction | 5,0 | Des fonctions existent, mais configuration et pilotage restent fragmentés |
| Emploi du temps | 4,5 | Première tranche opérationnelle ; calendrier et cycle de vie incomplets |
| Portail Parent | 4,0 | Bulletins accessibles ; présences et finances non exposées dans l'interface |
| Expérience Enseignant | 3,0 | Portail essentiellement consultatif, sans flux opérationnel complet |
| Onboarding établissement | 2,5 | Inscription possible, mais mise en service initiale bloquée par la configuration |
| Mobile et mode hors ligne | 2,0 | Application mobile et PWA présentes, sans synchronisation métier hors ligne |

Ces scores expriment une maturité produit perçue sur la base du code inspecté. Ils ne doivent pas être interprétés comme des résultats de tests utilisateurs.

## 2. Simulation des utilisateurs quotidiens

### Direction / promoteur
**Attente :** ouvrir l'établissement, paramétrer les cycles/classes/options, suivre les effectifs, les résultats, les impayés et les activités.

**Friction constatée :**
- L'inscription de l'établissement ne conduit pas à un établissement prêt à travailler.
- La création des classes et options n'est pas disponible dans le parcours API/UI vérifié.
- Les indicateurs de direction existent, mais les opérations de pilotage et les exports restent incomplets.

**Conséquence :** recours à une intervention technique ou à des manipulations de base de données pour démarrer. C'est un obstacle majeur à l'autonomie du client.

### Secrétariat / préfectorat
**Attente :** créer les dossiers, inscrire/réinscrire, affecter les classes, gérer les transferts et importer les listes.

**Friction constatée :**
- Les endpoints d'inscription et de transfert existent, mais le flux frontend n'est pas complet.
- L'import CSV existe côté backend, sans parcours d'import guidé dans l'interface.
- Certaines opérations de cycle de vie des élèves restent invisibles dans l'UI.

**Conséquence :** double saisie, appels API manuels ou fichiers parallèles, donc risque d'erreurs et perte de temps.

### Enseignant
**Attente :** voir ses classes et listes d'élèves, consulter son emploi du temps, faire l'appel, saisir les notes et transmettre les résultats.

**Friction constatée :**
- Les affectations et une vue d'emploi du temps sont consultables.
- La page de présence ne couvre pas encore correctement le scénario d'appel collectif de l'enseignant.
- La saisie et la soumission des notes par l'enseignant ne constituent pas encore un parcours UI complet.
- L'identification de l'enseignant dans l'emploi du temps doit afficher un nom lisible, pas un identifiant technique tronqué.

**Conséquence :** l'enseignant ne peut pas effectuer son travail quotidien sans intervention de la Direction ou sans outils externes.

### Comptable / caissier
**Attente :** consulter les frais dus, encaisser en CDF/USD, produire un reçu clair, suivre la caisse et clôturer la journée.

**Friction constatée :**
- Charges, paiements partiels, soldes, historique, contre-passations et contrôle des rôles sont des bases solides.
- Le reçu PDF doit être enrichi pour être remis à une famille.
- Une ouverture/clôture de caisse avec rapprochement et rapport journalier n'est pas démontrée comme parcours complet.
- Les paiements Mobile Money ne doivent pas être présentés comme intégrés : les éléments observés sont des stubs/mock, pas un flux de paiement réel vérifié.

**Conséquence :** risque opérationnel au guichet et dépendance à des registres parallèles.

### Parent
**Attente :** consulter les résultats, les bulletins, les absences, les frais et les annonces concernant son enfant.

**Friction constatée :**
- L'accès aux enfants liés et aux bulletins publiés est contrôlé.
- Les endpoints parent de présence et de situation financière existent, mais ces informations ne sont pas encore intégrées au parcours frontend vérifié.
- Les annonces et notifications ne forment pas encore un centre de communication utilisable.

**Conséquence :** le parent doit encore appeler l'école pour des informations courantes.

### Élève
**Attente :** consulter son profil, ses résultats, ses présences, ses bulletins et contester une note.

**Constat :** le portail élève est l'un des parcours les plus cohérents actuellement. Il reste à valider sur données réelles, appareils modestes et connexions instables.

## 3. Matrice priorisée des écarts

Priorités :
- **P0 — Bloquant métier :** empêche un établissement de démarrer ou d'exécuter ses opérations pédagogiques centrales.
- **P1 — Essentiel à l'exploitation :** nécessaire pour une utilisation quotidienne professionnelle et autonome.
- **P2 — Extension stratégique :** améliore la compétitivité, la résilience ou l'échelle, mais ne doit pas détourner l'équipe des parcours fondamentaux.

| ID | Priorité | Écart / résultat attendu | Dépendances | Critère d'acceptation vérifiable |
|---|---|---|---|---|
| AD-01 | P0 | Assistant de mise en service : profil établissement, année, périodes, cycles, classes, options et matières | Référentiels académiques | Un ADMIN configure un tenant neuf depuis l'UI, sans SQL manuel ; un tenant ne voit jamais les référentiels d'un autre |
| AD-02 | P0 | CRUD des classes et options, liaison classe-option et matières | AD-01 | Créer, modifier, consulter et désactiver selon règles métier ; validations et tests cross-tenant |
| AD-03 | P0 | Admission complète : dossier élève, inscription annuelle, affectation de classe, réinscription et transferts | AD-02, élèves, enrollments | Un secrétariat accomplit le parcours de bout en bout depuis l'UI ; doublons et transitions invalides sont bloqués |
| AD-04 | P0 | Import CSV guidé : modèle, prévisualisation, erreurs par ligne, confirmation et rapport | AD-03 | Import contrôlé, idempotence ou prévention des doublons, limites documentées, aucune écriture avant confirmation |
| AD-05 | P0 | Portail enseignant opérationnel : classes affectées, listes, appel collectif et soumission des notes | Affectations, présences, résultats | Un PROF ne voit et ne modifie que les élèves/classes/matières de ses affectations actives ; tests d'autorisation positifs et négatifs |
| AD-06 | P0 | Cycle bulletin depuis l'interface : préparation, revue, validation/publication, consultation et correction historisée | Résultats, délibérations | Un rôle autorisé émet un bulletin cohérent ; une correction conserve l'historique ; aucun bulletin non publié n'est visible au parent |
| AD-07 | P1 | Portail parent complet : présences, situation financière et annonces | API parent, annonces | Le parent ne voit que ses enfants liés ; données et dates cohérentes ; aucun accès inter-famille |
| AD-08 | P1 | Centre d'annonces et notifications in-app | Annonces, memberships | Rédaction, publication, ciblage et lecture par audience autorisée ; annonces publiées réellement visibles |
| AD-09 | P1 | Reçu PDF professionnel et opérations de caisse | Finance | Reçu avec établissement, numéro, élève, payeur, date, lignes, devise, montant, mode et référence ; rapport journalier rapprochable |
| AD-10 | P1 | Exports CSV des élèves, paiements, arriérés et états utiles | Services métier existants | Exports filtrés par tenant, autorisation, période et devise ; totaux réconciliables avec l'écran |
| AD-11 | P1 | UX de l'emploi du temps : calendrier semaine/jour, noms lisibles, édition et transitions de statut | Module timetable existant | Les conflits sont signalés ; toute modification est autorisée, historisée et revalidée atomiquement |
| AD-12 | P1 | Tests E2E des parcours critiques et test du dashboard Direction | AD-01 à AD-10 | Scénarios automatisés sur base temporaire isolée ; aucun test ne touche les bases existantes |
| AD-13 | P2 | Paiement Mobile Money réel | Contrat provider, webhooks, rapprochement | Provider contractuel identifié ; signatures vérifiées ; idempotence, rapprochement et tests sandbox ; aucun mock présenté comme paiement réel |
| AD-14 | P2 | Résilience hors ligne | Stratégie de synchronisation, stockage sécurisé | Consultation hors ligne explicitement définie ; conflits et synchronisation documentés ; données sensibles protégées |
| AD-15 | P2 | Application mobile élève et parent | API stable, stockage sécurisé | Sessions persistantes sécurisées, notifications et tests sur appareils Android modestes |
| AD-16 | P2 | SaaS commercial : plans, quotas, essai, facturation et suspension | Gouvernance produit et paiements | Cycle de vie abonnement testable, sans fuite de données ni verrouillage abusif des données client |
| AD-17 | P2 | RH, bibliothèque, curriculum avancé | Validation du besoin terrain | À engager seulement après validation de la demande et du modèle économique |

## 4. Ordre d'exécution recommandé

L'ordre ci-dessous suit les dépendances métier. Il évite de construire des écrans isolés qui ne peuvent pas fonctionner dans un établissement nouvellement créé.

### Lot 0 — Rendre un établissement configurable
1. Définir le modèle de configuration initiale et les règles de cycles/niveaux/options.
2. Créer les use cases, ports, adaptateurs, routes et tests de création des classes/options.
3. Construire l'assistant de configuration initiale.
4. Vérifier l'isolation multi-tenant et les permissions sur chaque opération.

**Sortie attendue :** un tenant vierge devient configurable sans accès SQL.

### Lot 1 — Boucler l'admission et la scolarité
1. Brancher les inscriptions et transferts sur les parcours UI.
2. Compléter l'affectation annuelle et la réinscription.
3. Ajouter l'import CSV guidé avec prévisualisation.
4. Compléter les opérations du dossier élève et leur historique.

**Sortie attendue :** un secrétariat peut inscrire une cohorte et affecter chaque élève à sa classe.

### Lot 2 — Rendre l'enseignant autonome
1. Exposer ses classes et listes d'élèves selon ses affectations.
2. Construire l'appel collectif avec correction contrôlée.
3. Construire la saisie de notes par matière/période et la soumission.
4. Maintenir la validation finale selon la gouvernance académique retenue.

**Sortie attendue :** l'enseignant accomplit ses tâches sans privilèges administratifs excessifs.

### Lot 3 — Fermer la chaîne résultats → délibération → bulletin
1. Vérifier les transitions et règles de calcul.
2. Construire l'interface de préparation et revue des délibérations.
3. Construire l'émission et la consultation des bulletins.
4. Améliorer le PDF et vérifier les corrections historisées.

**Sortie attendue :** un bulletin peut être produit, publié, consulté et corrigé sans manipulation technique.

### Lot 4 — Professionnaliser l'exploitation quotidienne
1. Compléter les portails parent.
2. Ajouter annonces et notifications visibles.
3. Enrichir les reçus et ajouter le rapprochement/clôture de caisse.
4. Ajouter exports autorisés et rapports de gestion.
5. Compléter l'expérience calendrier de l'emploi du temps.

**Sortie attendue :** l'établissement peut exploiter ses opérations courantes dans une interface cohérente.

### Lot 5 — Préparer un pilote maîtrisé
1. Tests E2E des parcours Direction, Secrétariat, Enseignant, Caissier, Parent et Élève.
2. Tests de sécurité inter-tenant et matrice RBAC/ABAC.
3. Tests de charge ciblés, sauvegarde/restauration et procédure de reprise.
4. Vérification des journaux, erreurs, support et procédures d'incident.
5. Pilote avec un établissement volontaire, formation et collecte structurée des retours.

**Sortie attendue :** décision Go/No-Go documentée sur des preuves, pas sur une impression de démonstration.

## 5. Exigences RDC à traiter comme critères produit

- **Monnaies :** CDF et USD doivent rester explicites dans les écrans, reçus, exports et rapprochements. Ne jamais additionner des devises différentes sans conversion documentée.
- **Connectivité :** les parcours critiques doivent être testés sur réseau lent et interruptions. Ne pas promettre le mode hors ligne tant que les données, conflits et règles de synchronisation ne sont pas implémentés.
- **Paiements :** Orange Money, M-Pesa, Airtel Money, Africell Money et banques sont des pistes d'intégration à évaluer ; aucun provider ne doit être annoncé comme opérationnel avant intégration et validation réelles.
- **Organisation scolaire :** les cycles, niveaux, options et règles de passage doivent être configurables selon le type d'établissement, sans coder en dur une seule structure.
- **Documents :** reçus, bulletins et exports doivent être lisibles, cohérents, datés et traçables.
- **Appareils :** vérifier l'ergonomie sur smartphone Android d'entrée de gamme, pas uniquement sur ordinateur de développement.

## 6. Garde-fous d'architecture et de livraison

1. Conserver l'architecture modulaire, les contrats et la séparation domaine/application/infrastructure/présentation.
2. Toute lecture ou écriture métier doit rester tenant-scoped ; ajouter des tests négatifs cross-tenant aux nouvelles routes.
3. Le frontend ne constitue jamais une frontière de sécurité : chaque permission doit être vérifiée côté backend.
4. Les enseignants sont limités à leurs affectations actives ; ne pas leur accorder les permissions ADMIN par commodité.
5. Les notes, délibérations, bulletins et écritures financières validés restent historisés ; pas de modification silencieuse.
6. Aucun frais ne doit être généré automatiquement lors d'une inscription sans règle métier explicitement validée.
7. Les migrations doivent être additives et testées sur des bases temporaires ; ne jamais modifier les bases locales existantes de l'utilisateur.
8. Chaque lot doit fournir tests unitaires, intégration HTTP, tests d'autorisation, critères de sortie et documentation mise à jour.
9. Ne pas confondre code présent, endpoint disponible, interface utilisable et intégration réellement opérationnelle.
10. Aucun déploiement, paiement réel, communication réelle ou changement sur `main` sans autorisation explicite.

## 7. Limites et vérifications restantes

- Les constats reflètent le code et la documentation consultés à la date indiquée. Ils doivent être revalidés au début de chaque lot, car les fonctionnalités évoluent.
- L'emploi du temps a été ajouté dans la branche de travail ; les anciens documents qui le décrivent comme totalement absent sont historiques et doivent être lus avec cette réserve.
- Le rapport ne certifie pas l'absence de vulnérabilités.
- Les parcours n'ont pas été testés avec des utilisateurs réels d'établissements.
- La qualité réelle des reçus, bulletins et écrans doit être évaluée sur des données de démonstration réalistes et sur plusieurs tailles d'écran.
- Le lancement commercial exige une validation terrain des procédures scolaires, financières et administratives propres aux établissements ciblés.

## 8. Décision recommandée

**Ne pas ajouter de nouvelles fonctionnalités périphériques avant la fermeture du Lot 0.** La première priorité est de permettre à un établissement vierge de configurer ses classes et options, puis d'enchaîner sur l'admission et le travail quotidien de l'enseignant.

La prochaine unité de travail recommandée est **Lot 0 / AD-01 et AD-02 : configuration initiale, classes et options**, avec une phase d'inspection technique avant toute modification, puis une implémentation isolée, des tests et une revue de sécurité.

---
Fin du rapport.


## Rectificatif — revalidation du Lot 0 (14 décembre 2026)

Une inspection complémentaire du code de la branche de travail a corrigé un constat initial : la création des classes et des options, leur consultation et l'association classe-option étaient déjà présentes dans les changements locaux de cette branche. Les routes et la page `ClassesPage` couvrent ces opérations ; les tests HTTP couvrent les créations, doublons, permissions et l'isolation tenant. Il ne faut donc pas les reconstruire.

Le Lot 0 est recentré sur :
- un assistant de mise en service qui orchestre les ressources déjà existantes (profil, année scolaire, calendrier, périodes, classes, options, matières) ;
- la gestion complète du curriculum commun et spécifique aux options ;
- la validation du modèle de cycles/niveaux avant d'ajouter des métadonnées ;
- les opérations de modification/désactivation avec préservation de l'historique ;
- la cohérence des doublons et des erreurs de conflit.

La page existante permettait l'affectation de matières au niveau classe, mais n'exposait pas le choix d'une option pourtant pris en charge par le contrat backend. La tranche a ajouté ce sélecteur, alimenté uniquement par les options actives associées à la classe.

Une anomalie de traitement des conflits dans la route d'association classe-option a également été corrigée : suppression d'un bloc `except sqlite3.IntegrityError` dupliqué et réponse 409 avec un message métier approprié.

Tests ciblés après ces corrections : 6 tests backend dans `test_academic_setup_http.py` et 19 tests frontend dans `ClassesPage.test.tsx`, tous réussis. Le contrat détaillé et les écarts restants sont décrits dans `lot-0-academic-configuration-contracts.md`.

Ce rectificatif prévaut sur les formulations antérieures de ce rapport qui présentaient la création des classes/options comme absente.


## Livraison complémentaire — assistant de mise en service (14 décembre 2026)

Un premier assistant de configuration académique est désormais accessible via `/app/setup` pour ADMIN. Il lit les ressources existantes et calcule une progression persistée sur cinq prérequis : année active, calendrier actif, période liée à cette année et à un calendrier actif, classes actives et matières actives. Les options/filières sont présentées comme facultatives afin de ne pas bloquer les établissements qui n'en utilisent pas.

L'assistant ne crée, n'active et ne clôture aucune ressource automatiquement. Il oriente vers les écrans existants de configuration. Il ne couvre pas encore le profil administratif de l'établissement, la validation terrain des cycles/niveaux ni les règles de curriculum détaillées.

La nouvelle page est réservée au rôle ADMIN via la permission de configuration académique. Le menu latéral et le titre de page ont été mis à jour. Les tests de progression, de cohérence année/calendrier, de reprise après erreur et de navigation ont été ajoutés.

Validation après cette livraison : 32 tests backend ciblés réussis ; 230 tests frontend réussis sur 49 fichiers ; Oxlint sans avertissement ni erreur ; TypeScript réussi ; build production réussi avec 804 modules transformés. La suite backend complète reste à exécuter avant clôture générale du lot.
