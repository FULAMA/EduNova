# EduNova — Spécifications fonctionnelles V1 et scénarios d’acceptation

**Version :** 1.0 — spécification de travail  
**Date :** 8 décembre 2026  
**Base de référence :** `main` — `0cfcaeb20b028250d8d6626fbcee333ca72c070c`  
**Marché de validation initial :** établissements privés et confessionnels à Kinshasa, RDC  
**Statut :** exigences proposées, à valider avec les établissements pilotes  
**Relation avec le code :** document de conception ; il n’autorise pas à modifier les règles métier existantes sans décision ratifiée.

---

## 1. Objet et périmètre

Ce document transforme les constats de l’audit initial en workflows, exigences vérifiables et scénarios d’acceptation. Il doit servir de base à la conception détaillée, au backlog et à la validation terrain.

### Objectifs produit

EduNova doit permettre à un établissement scolaire de :
1. créer et maintenir des dossiers élèves fiables ;
2. organiser les classes, années scolaires, périodes et affectations ;
3. effectuer les opérations quotidiennes de présence et de suivi pédagogique ;
4. saisir, contrôler et publier les résultats scolaires ;
5. gérer les frais, encaissements, reçus et arriérés sans ambiguïté monétaire ;
6. donner aux parents et élèves un accès limité aux informations qui les concernent ;
7. poursuivre les tâches essentielles malgré une connectivité irrégulière ;
8. prouver qui a fait quoi, quand et dans quel établissement.

### Hors périmètre de cette V1 de spécification

- Gestion complète de la paie, des ressources humaines et de la bibliothèque.
- Comptabilité générale et états financiers conformes à un référentiel comptable.
- Paiement mobile direct ou agrégation de prestataires avant étude d’intégration.
- Décision pédagogique automatique par IA.
- Admission universitaire, examens nationaux ou intégrations institutionnelles non confirmées.
- Application mobile native tant que le besoin et les coûts ne sont pas démontrés.
- Déploiement national avant validation de plusieurs pilotes.

---

## 2. Règles de lecture et niveaux de certitude

Chaque élément est classé comme suit :

- **OBSERVÉ** : présent dans le code ou l’interface inspectés sur la branche de référence.
- **PROPOSÉ** : exigence cible recommandée, non encore ratifiée.
- **À DÉCIDER** : règle métier ou choix de produit qui exige une décision de la direction produit et, si nécessaire, d’un établissement pilote.
- **À TESTER** : comportement qui doit être prouvé par des tests automatisés ou terrain.

Les critères d’acceptation ci-dessous définissent le résultat attendu ; ils ne prétendent pas que la fonctionnalité est déjà livrée.

---

## 3. Acteurs et matrice d’autorisation cible

Les rôles existants visibles dans le code comprennent notamment ADMIN, DIRECTION, ACCOUNTANT, CASHIER, PROF/TEACHER, PARENT et STUDENT. Le backend reste l’autorité d’autorisation ; la matrice frontend ne doit être qu’un miroir d’affichage.

| Fonction | ADMIN | DIRECTION | ACCOUNTANT | CASHIER | PROF/TEACHER | PARENT | STUDENT |
|---|---:|---:|---:|---:|---:|---:|---:|
| Paramétrage établissement | Oui | À décider | Non | Non | Non | Non | Non |
| Gestion des élèves | Oui | Oui | Lecture finance limitée | Lecture finance limitée | Classe affectée uniquement | Enfants liés | Soi-même |
| Classes et matières | Oui | Lecture | Non | Non | Affectations propres | Non | Non |
| Présences | Administration | À décider | Non | Non | Classe affectée | Enfant lié, lecture | Soi-même, lecture |
| Notes / résultats | Administration | Validation | Non | Non | Classe/matière affectée | Résultats publiés | Résultats publiés |
| Délibérations / publication | Oui | Oui selon politique | Non | Non | Non | Lecture publiée | Lecture publiée |
| Catalogue des frais | Oui | Oui | Lecture | Lecture | Non | Frais autorisés de l’enfant | Non |
| Encaissement | Oui | Oui | Oui | Oui, périmètre à préciser | Non | Paiement externe éventuel | Non |
| Correction / annulation paiement | Oui | Oui | Selon délégation | Non par défaut | Non | Non | Non |
| Utilisateurs et rôles | Oui | À décider | Non | Non | Non | Non | Non |
| Données de l’établissement | Selon droits | Selon droits | Périmètre finance | Périmètre caisse | Périmètre pédagogique | Enfants liés | Soi-même |

**Important :** cette matrice est une proposition cible, pas une autorisation à ouvrir les endpoints aux enseignants ou à d’autres rôles. Les routes de présence et plusieurs routes de résultats inspectées sont actuellement réservées à ADMIN. Tout changement doit passer par une décision métier, une analyse de menace et des tests d’autorisation négatifs.

---

## 4. Workflow WF-01 — Création et configuration d’un établissement

**Acteur principal :** ADMIN / responsable d’établissement  
**Statut :** OBSERVÉ partiellement (inscription, authentification et sélection de tenant existent) ; PROPOSÉ pour l’onboarding complet.

### Parcours cible

1. L’utilisateur crée le compte et l’établissement.
2. Il vérifie son adresse et termine l’authentification requise.
3. Il sélectionne l’établissement actif lorsqu’il appartient à plusieurs établissements.
4. Il complète l’identité de l’école : nom officiel, adresse, contacts, logo et fuseau horaire.
5. Il configure les cycles, niveaux et classes.
6. Il crée l’année scolaire et les périodes.
7. Il invite les membres du personnel et attribue les rôles.
8. Il importe les élèves ou ajoute les premiers dossiers.
9. Il vérifie un récapitulatif avant ouverture de l’espace opérationnel.

### Exigences

| ID | Exigence | Priorité |
|---|---|---|
| WF01-F01 | L’onboarding doit afficher les étapes restantes et leur statut | P0 |
| WF01-F02 | L’utilisateur doit pouvoir sauvegarder et reprendre la configuration | P0 |
| WF01-F03 | Les paramètres d’un établissement ne doivent jamais être appliqués à un autre tenant | P0 |
| WF01-F04 | L’année active et les périodes doivent être explicitement identifiées | P0 |
| WF01-F05 | L’application doit expliquer les prérequis manquants avant l’ouverture des opérations | P1 |

### Critères d’acceptation

- Un nouvel établissement peut terminer le paramétrage de base sans intervention SQL ni support développeur.
- Une session interrompue reprend à la dernière étape persistée.
- Un utilisateur appartenant à deux tenants ne voit aucune donnée de l’autre tenant après changement d’établissement.
- Une année scolaire ne devient active qu’après confirmation explicite.
- L’utilisateur reçoit un résumé des paramètres avant validation finale.

### Cas limites

- Nom d’établissement déjà utilisé : préciser si le nom est globalement unique ou seulement informatif.
- Création abandonnée : définir la durée de conservation du tenant incomplet.
- Plusieurs années actives : empêcher ou encadrer cette situation selon la règle métier.
- Compte créateur désactivé : définir le mécanisme de transfert de responsabilité.

**À DÉCIDER :** les champs obligatoires du profil établissement, les règles d’unicité et la politique d’activation de l’année.

---

## 5. Workflow WF-02 — Import, création et maintenance des dossiers élèves

**Acteurs :** secrétariat, ADMIN, DIRECTION  
**Statut :** OBSERVÉ : création individuelle via API et écran ; le formulaire frontend expose actuellement prénom, nom et e-mail, alors que le schéma backend accepte aussi téléphone et matricule. L’import en lot n’est pas établi dans le parcours inspecté.

### Parcours cible d’import

1. Le secrétariat télécharge un modèle CSV/XLSX.
2. Il importe un fichier.
3. EduNova analyse les colonnes et propose leur correspondance.
4. L’application valide les champs, formats et valeurs obligatoires.
5. Elle détecte les doublons probables sans fusion automatique.
6. L’utilisateur consulte un aperçu : lignes valides, avertissements, lignes bloquantes.
7. Il corrige les erreurs ou télécharge un rapport.
8. Il confirme l’import.
9. EduNova crée les dossiers et fournit un bilan avec identifiants.
10. L’utilisateur affecte les élèves à une année, une classe et une inscription.

### Exigences

| ID | Exigence | Priorité |
|---|---|---|
| WF02-F01 | Création individuelle et import en lot doivent partager les mêmes validations métier | P0 |
| WF02-F02 | Chaque élève doit avoir un identifiant interne stable | P0 |
| WF02-F03 | Le matricule doit suivre une règle d’unicité définie par établissement ou système | P0 |
| WF02-F04 | Les doublons potentiels doivent être présentés à l’utilisateur sans fusion automatique | P0 |
| WF02-F05 | L’import doit proposer aperçu, validation, confirmation et rapport de résultat | P0 |
| WF02-F06 | Les erreurs doivent identifier le numéro de ligne et le champ concerné | P0 |
| WF02-F07 | Un import relancé après timeout ne doit pas créer des dossiers en double | P0 |
| WF02-F08 | Les champs sensibles doivent être limités au strict nécessaire et aux rôles autorisés | P0 |
| WF02-F09 | Les modifications d’identité doivent être historisées selon la politique de conservation | P1 |

### Critères d’acceptation

- Un fichier avec 100 lignes valides et 5 invalides produit un rapport distinguant exactement les 100 lignes importables et les 5 lignes rejetées.
- Une ligne portant un matricule déjà utilisé est signalée et n’écrase jamais un dossier existant.
- Deux élèves ayant le même nom ne sont pas fusionnés automatiquement.
- Une relance du même lot avec la même clé d’import ne crée pas de doublons.
- Un utilisateur non autorisé ne peut ni exporter ni consulter les champs personnels hors de son périmètre.
- L’export du rapport d’erreurs ne révèle pas de données d’un autre tenant.

### Cas limites

- Élève sans e-mail ou sans téléphone.
- Fratrie partageant un même contact.
- Changement de nom ou correction orthographique.
- Réinscription après interruption de scolarité.
- Élève transféré depuis un autre établissement.
- Matricule historique absent, dupliqué ou mal formé.
- Fichier contenant des accents, séparateurs décimaux ou dates au format local.

**À DÉCIDER :** structure canonique du dossier élève, règles de matricule, champs requis selon cycle et traitement des élèves transférés.

---

## 6. Workflow WF-03 — Année, classe, inscription et promotion

**Acteurs :** ADMIN, DIRECTION, secrétariat  
**Statut :** OBSERVÉ : années, classes, affectations et écrans d’inscription existent à différents niveaux ; parcours complet à tester.

### Parcours cible

1. Créer ou sélectionner l’année scolaire.
2. Vérifier les périodes et dates.
3. Vérifier les classes et leur capacité.
4. Sélectionner un élève existant ou créer son dossier.
5. Créer une inscription dans l’année.
6. Affecter la classe et le cycle.
7. Confirmer l’inscription.
8. Enregistrer les changements de classe, transferts ou promotions sans écraser l’historique.
9. Clôturer l’année selon les règles validées.

### Exigences

- Une inscription doit être liée à un élève, un tenant, une année et une classe.
- Les changements d’affectation doivent préserver l’historique.
- Une réinscription ne doit pas créer un nouvel élève par défaut.
- Les doublons d’inscription dans la même année doivent être empêchés ou explicitement gérés.
- Une classe inactive ne doit pas être proposée pour une nouvelle inscription.
- La promotion doit être une opération contrôlée, avec aperçu et possibilité de corriger avant validation.

### Critères d’acceptation

- Le système empêche une double inscription active identique dans le même établissement et la même année, sauf règle explicite.
- Une promotion en lot présente le nombre d’élèves concernés et les cas bloquants avant confirmation.
- L’historique d’un élève conserve ses anciennes classes et années.
- Un transfert ne supprime ni les résultats ni les reçus déjà enregistrés.
- Une clôture d’année ne permet pas de modifier silencieusement des données publiées.

**À DÉCIDER :** capacité de classe, règles de redoublement, transfert, désinscription, promotion automatique ou manuelle et verrouillage de fin d’année.

---

## 7. Workflow WF-04 — Présences et absences par classe

**Acteurs cibles :** enseignant affecté, surveillant ou ADMIN selon politique  
**Statut :** OBSERVÉ : endpoint roster de classe présent, mais les routes de présence inspectées sont limitées à ADMIN ; l’écran actuel enregistre un seul élève à la fois.

### Parcours cible

1. L’utilisateur choisit sa classe autorisée.
2. Le système propose la date et la période pertinentes.
3. Il charge le roster des élèves inscrits dans cette classe à cette date.
4. Chaque élève reçoit un statut : présent, absent ou en retard.
5. L’utilisateur peut marquer un groupe puis corriger individuellement.
6. Il ajoute un motif ou une justification si la politique le demande.
7. Il vérifie le récapitulatif.
8. Il soumet le relevé.
9. Le système confirme les enregistrements et signale les conflits.
10. Les corrections ultérieures sont historisées avec motif et version.

### Exigences

| ID | Exigence | Priorité |
|---|---|---|
| WF04-F01 | Charger la liste de classe pour une date et une période données | P0 |
| WF04-F02 | Permettre le pointage collectif sans requête individuelle manuelle répétée | P0 |
| WF04-F03 | Afficher clairement les statuts PRESENT, ABSENT et LATE | P0 |
| WF04-F04 | Permettre un brouillon local si le réseau est indisponible, après validation sécurité | P1 |
| WF04-F05 | Éviter les doubles relevés pour un élève, une classe, une date et une période | P0 |
| WF04-F06 | Une correction doit exiger un motif, un auteur et une version attendue | P0 |
| WF04-F07 | Afficher le taux de présence avec le numérateur et le dénominateur explicites | P1 |
| WF04-F08 | L’accès d’un enseignant doit être limité à ses affectations | P0 |

### Critères d’acceptation

- Une classe de 50 élèves peut être pointée dans une seule vue.
- Le système ne marque jamais automatiquement absent un élève dont le statut n’a pas été confirmé, sauf décision métier explicite.
- Une soumission en double est détectée et ne double pas les relevés.
- Une correction concurrente produit un conflit explicite et impose un rechargement.
- Un enseignant ne peut pas charger le roster d’une classe non affectée.
- Les statistiques excluent ou incluent les jours non ouvrés selon une règle documentée et testée.

### Cas limites

- Élève inscrit après la date du pointage.
- Élève transféré de classe en cours de période.
- Jour férié ou fermeture exceptionnelle.
- Absence justifiée ultérieurement.
- Double séance le même jour.
- Coupure réseau au milieu de la soumission.
- Deux utilisateurs modifient le même relevé simultanément.

**À DÉCIDER :** définition d’une séance, pointage par jour ou par cours, rôle du surveillant, règle d’absence par défaut et politique de justification.

---

## 8. Workflow WF-05 — Notes, dossiers académiques et délibération

**Acteurs cibles :** enseignant, titulaire, direction, ADMIN  
**Statut :** OBSERVÉ : dossiers académiques, résultats, validation, correction, historique et délibération existent ; les routes d’écriture inspectées sont réservées à ADMIN. Le portail enseignant actuel ne fournit pas de saisie de notes.

### Parcours cible

1. L’enseignant ouvre une classe et une matière qui lui sont affectées.
2. Il sélectionne la période et l’évaluation.
3. Il saisit les notes et vérifie les absences ou valeurs manquantes.
4. Il enregistre un brouillon.
5. Il soumet les notes pour validation.
6. La direction vérifie les anomalies et valide la période.
7. Le système calcule les moyennes selon une politique versionnée.
8. La délibération est préparée et validée par les rôles autorisés.
9. Le bulletin est préparé puis publié.
10. Une correction post-publication suit une procédure versionnée et auditée.

### Exigences

- Une note doit être associée à un élève, une matière, une évaluation, une période et une année.
- Les barèmes, coefficients et règles d’arrondi doivent être explicites.
- Les valeurs manquantes ne doivent pas être converties silencieusement en zéro.
- Une note ne peut être modifiée après validation sans procédure de correction.
- Le système doit conserver l’auteur, la date, la version et le motif de correction.
- La délibération doit être reproductible à partir des règles et données de la version concernée.
- L’IA peut suggérer une appréciation, mais ne peut pas valider une note, une délibération ou une promotion.

### Critères d’acceptation

- Une note hors barème est rejetée avec un message compréhensible.
- Une moyenne peut être recalculée à partir des notes et coefficients persistés.
- Une modification concurrente est rejetée si la version attendue n’est plus courante.
- Une correction après validation conserve l’ancienne valeur et le motif.
- Un enseignant ne peut saisir que les matières et classes qui lui sont attribuées.
- Un parent ne voit jamais un dossier non publié.
- Un bulletin publié est lié à une version de délibération et de dossier académique.

**À DÉCIDER :** nomenclature des évaluations, pondérations, barèmes, arrondis, règles par cycle, seuils de réussite et acteurs habilités à valider.

---

## 9. Workflow WF-06 — Frais, paiements, reçus et arriérés

**Acteurs :** ADMIN, DIRECTION, ACCOUNTANT, CASHIER  
**Statut :** OBSERVÉ : endpoints de charges, paiements, reçus, catalogue de frais, affectation, arriérés, rappels et correction de paiement présents. Les rôles financiers sont définis dans le backend.

### Parcours cible

1. La direction configure un type de frais avec période, montant, devise et cible.
2. Elle publie le barème.
3. Elle affecte les frais à un élève ou à une classe.
4. Le système crée les charges correspondantes selon les règles métier.
5. Le caissier sélectionne l’élève et consulte les charges ouvertes.
6. Il saisit le montant reçu et le mode de paiement.
7. Le système enregistre une opération idempotente.
8. Un reçu numéroté est généré.
9. Le solde restant est recalculé.
10. Les corrections ou annulations sont réservées aux rôles autorisés, avec motif et trace d’audit.

### Exigences

- USD et CDF doivent rester des devises distinctes.
- Aucun taux de change ne doit être appliqué sans date, source et autorisation.
- Les paiements partiels doivent être gérés si la politique de l’établissement les autorise.
- Une clé d’idempotence doit empêcher le double encaissement lors d’une relance.
- Un reçu doit référencer le paiement et son état.
- Une correction ne doit pas effacer l’opération initiale.
- Les utilisateurs caisse ne doivent pas pouvoir modifier le catalogue des frais ni corriger librement un paiement.
- Les paiements mobile money ne sont considérés confirmés qu’après preuve vérifiable du prestataire, jamais sur la seule déclaration du parent.

### Critères d’acceptation

- Un paiement de 10 USD ne modifie pas le solde CDF.
- Une requête répétée avec la même clé d’idempotence ne crée pas un second paiement.
- Le reçu contient un numéro unique, la date, l’établissement, l’élève, le montant, la devise et l’état.
- Une correction de paiement exige un motif et produit une trace consultable par un rôle habilité.
- Un caissier ne peut ni publier un barème ni corriger un paiement si ces permissions ne lui sont pas accordées.
- Un paiement non confirmé par un prestataire externe ne réduit pas les arriérés.

**À DÉCIDER :** modes de paiement autorisés, paiement partiel, excédent, remboursement, transfert de solde, taux de change et politique de clôture de caisse.

---

## 10. Workflow WF-07 — Portail parent et portail élève

**Acteurs :** parent/responsable, élève  
**Statut :** OBSERVÉ : association parent-enfant, consultation des bulletins publiés, téléchargement PDF et portail élève avec périodes, résultats, présences et bulletins. Les erreurs réseau indiquent l’absence de données hors ligne.

### Parcours parent cible

1. Le parent s’authentifie.
2. Il voit uniquement les enfants liés et autorisés.
3. Il sélectionne un enfant.
4. Il consulte les bulletins publiés.
5. Il consulte les présences et informations financières autorisées.
6. Il reçoit des notifications configurées par l’école.
7. Il peut signaler une erreur ou contacter l’établissement.

### Parcours élève cible

1. L’élève s’authentifie avec un compte associé par l’établissement.
2. Il consulte son profil, ses périodes, ses résultats publiés, ses présences et ses bulletins.
3. Il télécharge un document autorisé.
4. Il voit clairement la date de dernière synchronisation et l’état de connexion.
5. Il ne peut modifier aucune donnée officielle.

### Exigences

- L’association parent-enfant doit être vérifiée, révocable et auditée.
- Un parent ne doit pas pouvoir deviner ou modifier l’identifiant d’un autre élève pour accéder à son dossier.
- Les bulletins non publiés ne sont pas visibles.
- Les documents téléchargés ne doivent pas être servis à partir d’un identifiant sans contrôle d’autorisation.
- Les notifications doivent éviter d’exposer des données sensibles sur un écran verrouillé.
- Le mode hors ligne ne doit pas conserver indéfiniment des données personnelles sur un appareil partagé.

### Critères d’acceptation

- Un parent ayant deux enfants peut passer de l’un à l’autre sans réauthentification et sans mélange des données.
- Un parent non lié reçoit un refus d’accès même s’il connaît l’identifiant de l’élève.
- Un bulletin préparé mais non publié n’apparaît pas dans le portail.
- Un compte élève ne peut pas consulter le dossier d’un autre élève.
- Une session expirée ne laisse pas l’écran afficher des données sensibles à un nouvel utilisateur de l’appareil.

**À DÉCIDER :** âge minimal et supervision des comptes élèves, types de responsables autorisés, procédure de contestation et contenu exact du portail parent.

---

## 11. Workflow WF-08 — Continuité hors ligne et synchronisation

**Acteurs :** tous les utilisateurs mobiles autorisés  
**Statut :** PROPOSÉ ; aucune capacité d’écriture hors ligne complète n’est établie par l’inspection actuelle.

### Principes non négociables

- L’interface indique explicitement hors ligne, en attente, synchronisé ou en conflit.
- Une donnée locale n’est jamais présentée comme enregistrée sur le serveur.
- Les opérations sensibles ne sont pas rejouées sans mécanisme d’idempotence.
- Les données locales sont minimisées, protégées et supprimées selon une politique définie.
- Les conflits ne sont jamais résolus silencieusement par « dernier écrit gagnant » pour les notes, paiements ou dossiers officiels.

### Critères d’acceptation

- Une saisie hors ligne est identifiée comme brouillon local.
- Après reconnexion, l’utilisateur voit le nombre d’éléments synchronisés et ceux en conflit.
- Une même opération rejouée ne crée pas de doublon.
- Une donnée modifiée sur deux appareils déclenche un conflit explicite.
- La déconnexion ou le changement de compte purge ou verrouille les données locales selon la politique retenue.
- Les données personnelles mises en cache sont chiffrées si la technologie et le modèle de menace le requièrent.

**À DÉCIDER :** modules autorisés hors ligne en premier. Recommandation : commencer par lecture limitée et pointage brouillon ; ne pas activer paiement ou publication hors ligne dans la première itération.

---

## 12. Exigences transversales de qualité

| ID | Domaine | Exigence mesurable proposée |
|---|---|---|
| NFR-SEC-01 | Isolation | 100 % des tests négatifs inter-tenant doivent être bloqués |
| NFR-SEC-02 | RBAC | Tests automatiques pour chaque route sensible et chaque rôle |
| NFR-SEC-03 | Audit | Toute correction de note, présence ou paiement doit identifier l’acteur, l’horodatage, le motif et la version |
| NFR-PRIV-01 | Minimisation | Aucun champ personnel sans finalité et rôle d’accès documentés |
| NFR-RES-01 | Reprise | Une coupure réseau ne doit produire ni perte silencieuse ni doublon |
| NFR-PERF-01 | Performance | Objectif à mesurer sur appareil Android modeste et réseau lent ; seuils chiffrés après test terrain |
| NFR-UX-01 | Réussite | Au moins 90 % de réussite sans assistance sur les tâches P0 après formation courte |
| NFR-UX-02 | Accessibilité | Audit WCAG 2.2 AA ciblé sur les parcours critiques |
| NFR-OPS-01 | Sauvegarde | Restauration complète testée et documentée, pas seulement sauvegarde créée |
| NFR-LOC-01 | Localisation | USD/CDF explicites, français clair, dates et formats imprimables adaptés |

---

## 13. Plan de tests d’acceptation

Les scénarios suivants doivent devenir des tests automatisés backend/frontend, puis des tests utilisateurs sur environnement pilote.

| ID | Scénario | Résultat attendu |
|---|---|---|
| AT-01 | ADMIN crée un établissement et termine l’onboarding | Tenant actif et configuration persistée |
| AT-02 | Utilisateur d’un tenant tente de lire un autre tenant | 403/404 sans fuite de données |
| AT-03 | Secrétaire importe un fichier avec doublons et erreurs | Aperçu, rapport, aucune fusion automatique |
| AT-04 | Import répété après timeout | Aucun doublon |
| AT-05 | Élève réinscrit l’année suivante | Même identité, nouvelle inscription historique |
| AT-06 | Enseignant tente de charger une classe non affectée | Accès refusé |
| AT-07 | Une classe entière est pointée | Roster complet, récapitulatif et confirmation |
| AT-08 | Deux utilisateurs pointent le même élève simultanément | Conflit explicite, pas de doublon |
| AT-09 | Note hors barème | Rejet avec erreur compréhensible |
| AT-10 | Correction après validation | Version antérieure conservée, motif obligatoire |
| AT-11 | Parent tente d’accéder à un enfant non lié | Accès refusé |
| AT-12 | Parent consulte un bulletin non publié | Bulletin non visible |
| AT-13 | Caissier enregistre un paiement partiel USD | Paiement et solde USD cohérents |
| AT-14 | Même paiement envoyé deux fois | Une seule opération comptabilisée |
| AT-15 | Paiement externe en attente | Aucun solde réduit avant confirmation |
| AT-16 | Coupure réseau pendant saisie de présence | Brouillon identifié, synchronisation contrôlée |
| AT-17 | Changement de compte sur appareil partagé | Données de l’ancien compte protégées |
| AT-18 | Restauration de sauvegarde | Données restaurées et contrôles d’intégrité réussis |

---

## 14. Benchmark concurrentiel — implications produit

Prix et fonctions issus des pages commerciales publiques consultées le 8 décembre 2026. Ils peuvent changer et ne sont pas des devis contractuels.

| Concurrent | Offre publique repérée | Fonctions mises en avant | Implication pour EduNova |
|---|---|---|---|
| School Hub DRC | 15 USD/mois Standard, 30 USD/mois Premium ; 180 et 220 USD/an sur les offres annuelles | Import, notes, bulletins, présence, messagerie, finance, PWA | La migration des données, le support WhatsApp et le prix accessible sont des attentes concurrentielles |
| Ardoise | 300 USD/an Ascension, 590 USD/an Prime | Bulletins RDC, frais, présence, hors ligne, assistant d’aide, modules additionnels | L’adaptation locale et le fonctionnement hors ligne sont des différenciateurs visibles |
| Edu Manage Pro | 30 USD/mois affichés | Gestion scolaire étendue, EXETAT, comptabilité, paie, portails, SMS/email | Les suites généralistes présentent un périmètre fonctionnel large |
| Scolaby RDC | Tarification par plafond d’apprenants ; montants non reproduits ici faute de vérification fiable de la grille complète | Import universel, multi-cycles, finances en FC, portails, IA, groupe scolaire | L’import, la couverture multi-cycles et la gestion de groupe sont des axes de concurrence |

### Positionnement à tester

EduNova ne devrait pas se différencier par une liste plus longue de modules. La proposition à tester est :

**« Un système scolaire fiable, sécurisé et simple à prendre en main, conçu pour les réalités opérationnelles des établissements congolais. »**

Les preuves à construire :
- migration d’un registre existant sans perte ni doublon ;
- appel d’une classe en peu d’actions ;
- saisie de notes contrôlée et traçable ;
- reçu fiable et rapprochement par devise ;
- consultation parent sécurisée ;
- fonctionnement tolérant aux interruptions réseau ;
- formation et support mesurables.

### Politique de prix

Aucun tarif EduNova n’est recommandé à ce stade. Les prix publics concurrents sont des repères, pas une preuve de volonté de payer. Le prix doit être testé avec des directions d’écoles et prendre en compte l’installation, l’import, la formation, le support, l’hébergement, la sauvegarde et le coût des notifications.

---

## 15. Recherche terrain — protocole minimum

### Établissements

Cible de recrutement initiale : 2 à 3 établissements privés ou confessionnels de Kinshasa, avec des tailles et niveaux de maturité numérique différents.

### Entretiens

- 2 responsables de direction ;
- 2 secrétaires ;
- 2 comptables ou caissiers ;
- 4 enseignants ;
- 4 parents ;
- éventuellement 2 élèves majeurs ou représentants autorisés selon les règles applicables.

Cet échantillon est qualitatif et exploratoire ; il ne permet pas d’extrapoler à toutes les écoles de RDC.

### Questions d’entretien

1. Comment se déroule aujourd’hui l’inscription d’un nouvel élève ?
2. Où sont conservées les listes et comment les erreurs sont-elles corrigées ?
3. Comment l’appel est-il réalisé et combien de temps prend-il ?
4. Comment les notes passent-elles du cahier au bulletin ?
5. Qui valide les résultats et comment les corrections sont-elles tracées ?
6. Comment un parent vérifie-t-il les frais et obtient-il un reçu ?
7. Quelles opérations échouent lorsque le réseau ou le courant est interrompu ?
8. Quel outil est déjà utilisé et quel coût total représente-t-il ?
9. Quel problème l’école paierait-elle réellement pour résoudre ?
10. Qu’est-ce qui empêcherait l’adoption d’un nouvel outil ?

### Mesures à relever

- temps réel par tâche ;
- nombre d’étapes et de saisies répétées ;
- taux de réussite sans aide ;
- erreurs et retours en arrière ;
- demandes d’assistance ;
- coût actuel du processus ;
- volonté de payer exprimée et, surtout, engagement à tester/payer ;
- rétention après deux et quatre semaines.

Utiliser des données fictives ou anonymisées dans les tests. Ne pas importer de vrais dossiers d’enfants dans un environnement de démonstration non sécurisé.

---

## 16. Décisions métier bloquantes avant implémentation

| ID | Décision | Pourquoi elle est bloquante |
|---|---|---|
| DEC-01 | Champs obligatoires et matricule élève | Identité, doublons et import |
| DEC-02 | Politique d’inscription, transfert, redoublement et promotion | Historique scolaire et intégrité |
| DEC-03 | Rôles autorisés à saisir et corriger les présences | Sécurité et responsabilité |
| DEC-04 | Définition d’une séance de présence | Calcul des taux et absence |
| DEC-05 | Barèmes, coefficients, arrondis et évaluations | Calcul des résultats |
| DEC-06 | Autorité de validation des dossiers et délibérations | Publication officielle |
| DEC-07 | Règles de frais, paiements partiels et excédents | Cohérence financière |
| DEC-08 | Politique USD/CDF et taux de change | Fiabilité des soldes |
| DEC-09 | Durée de conservation et effacement des données | Confidentialité et conformité |
| DEC-10 | Modules autorisés hors ligne | Risques de conflit et de sécurité |
| DEC-11 | Premier segment et profil d’école pilote | Priorisation et commercialisation |
| DEC-12 | Modèle de tarification et niveau de support | Viabilité économique |

---

## 17. Ordre de réalisation recommandé

1. Ratifier les décisions métier bloquantes.
2. Corriger les écarts de permissions et définir la matrice backend officielle.
3. Livrer import et migration des dossiers élèves.
4. Concevoir le pointage collectif par classe.
5. Compléter le portail enseignant pour les tâches validées.
6. Finaliser le workflow notes → validation → délibération → bulletin.
7. Améliorer le parcours finance et la traçabilité de caisse.
8. Étendre le portail parent aux informations autorisées.
9. Concevoir le mode hors ligne sur un périmètre limité.
10. Piloter, mesurer et corriger avant l’élargissement commercial.

**Règle de gouvernance :** aucune exigence ne doit être considérée comme terminée parce que son écran existe. La définition de terminé exige le parcours complet, les contrôles d’accès, les tests négatifs, la gestion des erreurs, l’accessibilité minimale et l’acceptation par les utilisateurs concernés.

---

## 18. Sources externes de contexte marché

- School Hub DRC, tarifs et fonctionnalités : https://schoolhubdrc.app/logiciel-gestion-scolaire-rdc
- Ardoise, offres et prix : https://myardoise.com/tarifs/
- Edu Manage Pro, catalogue public : https://www.edurdc.com/produits/school-management/
- Scolaby RDC, positionnement et modules : https://scolaby.com/rdc
- Banque mondiale / ERIC, *An Assessment of Digital Readiness of Secondary Schools in the DRC*, septembre 2024 : https://eric.ed.gov/?id=ED679793
- Banque mondiale, résumé des contraintes d’infrastructure des écoles publiques : https://thedocs.worldbank.org/en/doc/d3291c08f4b645fdc31be4908947ef6b-0140022025/related/6EDU-WP-5-Une-valuation-de-l-tat-de-l-Etat-de-Preparation-Numerique-des-Ecoles-Secondaires-en-Republique-Democratique-du-Congo.pdf
- ACP, proposition de modification du Code du Numérique soumise au Sénat, 28 septembre 2026 : https://acp.cd/nation/rdc-une-proposition-de-loi-portant-modification-du-code-numeriquesoumise-au-senat/

---

## 19. État de validation

| Élément | Statut |
|---|---|
| Inspection du code de référence | Réalisée sur les fichiers identifiés dans le dépôt |
| Exigences fonctionnelles | Rédigées, à ratifier |
| Critères d’acceptation | Rédigés, à convertir en tests |
| Matrice d’autorisation cible | Proposition non ratifiée |
| Benchmark concurrentiel | Recherche publique initiale, à vérifier périodiquement |
| Recherche utilisateur | Non réalisée |
| Tests d’utilisabilité | Non réalisés |
| Décisions métier bloquantes | Ouvertes |
| Validation juridique | À faire par conseil compétent |
| Développement de ces exigences | Non commencé dans cette PR |

**Conclusion :** EduNova doit être construit autour des opérations réelles des établissements. La prochaine étape n’est pas d’ajouter immédiatement du code : c’est de faire valider les règles métier, de confronter les workflows aux utilisateurs et de convertir les critères d’acceptation en tests reproductibles.
