# EduNova — Analyse fonctionnelle et benchmark concurrentiel RDC

**Version :** 1.0 — analyse de travail  
**Date :** 8 décembre 2026  
**Référence applicative :** main, commit 0cfcaeb20b028250d8d6626fbcee333ca72c070c  
**Marché initial étudié :** écoles privées et confessionnelles de Kinshasa, puis RDC  
**Méthode :** inspection statique des routes, services, écrans et tests du dépôt ; comparaison des offres publiquement décrites par les concurrents.  
**Limite :** aucun test de démonstration concurrente, contrat client, test utilisateur EduNova ou audit de production n'est revendiqué. Les fonctions concurrentes sont des déclarations commerciales publiques, pas des fonctionnalités vérifiées indépendamment.

---

## 1. Synthèse exécutive

EduNova possède déjà un noyau logiciel crédible : authentification et adhésions multi-tenant, gestion des élèves, référentiels académiques, années et périodes, affectations d'élèves, présence, dossiers académiques, délibérations, bulletins, contestations de notes, frais et paiements, portails parent/élève, affectations enseignants, tableau de bord et fonctions IA pédagogiques.

Mais le produit n'est pas encore un ERP scolaire complet prêt à affronter les solutions RDC les plus visibles. Les lacunes majeures sont moins le nombre de modules que la continuité des workflows :
- l'enseignant ne dispose pas encore d'un parcours quotidien complet pour saisir les notes et présences dans son périmètre ;
- les présences sont enregistrées individuellement dans le parcours observé ;
- l'import massif Excel/CSV n'a pas été identifié ;
- les bulletins, délibérations et litiges disposent d'API, mais le parcours UI complet n'a pas été identifié ;
- le portail parent/élève est essentiellement consultatif et limité ;
- aucun paiement Mobile Money direct n'a été identifié ;
- aucune synchronisation hors ligne en écriture n'a été identifiée ;
- planning/emploi du temps, communication parent-enseignant, RH/paie, discipline et services scolaires ne sont pas établis comme workflows livrés.

**Conclusion produit :** EduNova doit d'abord devenir le système fiable qui permet à une école de réaliser sans rupture son cycle élève → inscription → classe → présence → notes → bulletin → frais → paiement → consultation parent. Ajouter des modules périphériques avant de terminer ce cycle augmenterait la surface de maintenance sans résoudre les principaux irritants.

## 2. Inventaire fonctionnel EduNova

Légende :
- **API + UI** : route backend et écran frontend identifiés.
- **API partielle** : capacité backend présente, parcours utilisateur incomplet ou non identifié.
- **UI partielle** : écran présent, couverture du workflow incomplète.
- **À valider** : code repéré, mais fonctionnement de bout en bout non prouvé.
- **Non identifié** : aucune implémentation correspondante repérée dans les chemins inspectés.

| Domaine | État observé | Diagnostic |
|---|---|---|
| Inscription établissement / connexion / sélection tenant | API + UI | Base présente ; assistant de configuration complet de l'école non identifié |
| Authentification forte | API + UI partielle | 2FA présente ; parcours de récupération et expérience complète à tester |
| Élèves | API + UI | Liste, création et détection de doublons ; formulaire observé plus pauvre que le schéma API |
| Import de masse | Non identifié | Import CSV/XLSX, aperçu, rapport d'erreurs et idempotence à construire |
| Années, périodes, classes, matières | API + UI partielle | Référentiels présents ; configuration RDC par cycle/filière à confirmer |
| Inscriptions, affectations, promotions | API + UI partielle / à valider | Modèle d'affectation et opérations présentes ; parcours complet et cas de transfert à tester |
| Affectations enseignants | API + UI partielle | Modèle et endpoint d'affectation présents ; portail enseignant observé surtout en lecture des affectations |
| Présences | API + UI partielle | Roster et enregistrement présents ; accès observé réservé à ADMIN, saisie individuelle, pas de workflow collectif |
| Notes et dossiers académiques | API partielle | Création, validation, correction versionnée et historique ; saisie enseignant et UI complète non identifiées |
| Délibérations et bulletins | API partielle | Préparation, publication, correction et rendu PDF présents ; parcours de bout en bout dans l'UI à construire/valider |
| Contestations de notes | API partielle | Soumission, examen et résolution présents ; UI dédiée non identifiée ; contrôle enseignant renforcé dans PR #29 |
| Finances scolaires | API + UI | Catalogue de frais, paiements, caisse et corrections auditées ; rapprochement complet et scénarios réels à valider |
| Multi-devises | API + UI partielle | USD et CDF séparés dans les agrégats observés ; tester tous les cas d'arrondi, de correction et de reçu |
| Mobile Money | Non identifié comme intégration de paiement confirmée | Enregistrer un paiement dans l'application ne prouve pas la confirmation d'une transaction Orange Money/Airtel/M-Pesa |
| Tableau de bord direction | API + UI | Effectifs et indicateurs financiers par classe repérés ; rapports réglementaires et exports avancés à compléter |
| Portail parent | API + UI | Association parent-enfant et bulletins publiés ; frais, présences, notifications et messagerie non établis |
| Portail élève | API + UI | Profil, périodes, résultats, présence et bulletins ; hors-ligne et expérience mobile à tester |
| IA pédagogique | API | Feedback de bulletin, diagnostic de risque et résumé parent repérés ; accès global enseignant restreint par PR #29 en attente de CI |
| Planning / emploi du temps | Non identifié | Construction d'horaires, salles, conflits et publication à concevoir |
| Communication SMS / WhatsApp | Non identifié comme workflow livré | Les adaptateurs ou fournisseurs présents dans l'architecture ne suffisent pas à prouver un workflow de communication opérationnel |
| RH / paie / congés | Non identifié | Hors périmètre du MVP conseillé |
| Discipline / transport / cantine / bibliothèque / internat | Non identifié | Modules périphériques à différer |
| Offline en écriture | Non identifié | Pas de stockage local sécurisé ni de synchronisation de mutations démontrés |
| Sauvegarde / restauration | À valider | Exiger un exercice de restauration documenté, pas seulement l'existence d'un script ou d'une sauvegarde |
| Support / onboarding / formation | Partiel / à valider | Parcours d'adoption et aide contextuelle à renforcer |

## 3. Analyse des workflows critiques

### WF-A — Onboarding établissement

**Présent :** inscription, authentification, sélection du tenant, profil école et référentiels séparés.

**Manque :** un assistant qui guide la direction jusqu'à un établissement réellement prêt : identité, cycles, classes, année active, périodes, personnel, rôles, frais et import initial.

**Critère de sortie :** un directeur non technique peut configurer son établissement et inscrire son premier élève sans assistance développeur ni intervention SQL.

### WF-B — Dossier élève et inscription

**Présent :** création individuelle, liste, détection de doublons, année, classe et affectations.

**Manque :** import en lot robuste, réinscription guidée, gestion des transferts, aperçu des promotions et rapport d'erreurs.

**Critère de sortie :** importer un fichier d'élèves, corriger les anomalies, confirmer les créations et affecter chaque élève à une classe sans doublon ni perte d'historique.

### WF-C — Travail quotidien de l'enseignant

**Présent :** modèle TeacherAssignment, affectations par classe/matière/année et écran de consultation des affectations.

**Manque :** un véritable espace de travail avec classes autorisées, roster, présence collective, encodage des notes par matière, brouillons, validation et historique.

**Critère de sortie :** un enseignant peut terminer ses tâches quotidiennes sans voir ni modifier les élèves, classes ou matières qui ne lui sont pas affectés.

### WF-D — Résultats et bulletins

**Présent :** dossiers académiques, validation, correction versionnée, délibération, publication, correction de bulletin et PDF côté API.

**Manque :** parcours visuel guidé : période → saisie → contrôles → anomalies → délibération → validation → publication → consultation parent/élève.

**Critère de sortie :** une direction peut suivre l'état de chaque classe et identifier les notes manquantes avant la publication.

### WF-E — Frais et paiements

**Présent :** catalogue de frais, enregistrement des paiements, reçus/états et corrections compensatoires avec séparation USD/CDF.

**Manque :** échéanciers, paiements partiels UX complets, rapprochement, relances, dépenses et intégration Mobile Money confirmée par webhook/référence opérateur.

**Critère de sortie :** chaque paiement est rapprochable, idempotent, dans sa devise, associé à un reçu et corrigé sans effacer l'historique.

### WF-F — Portails familles

**Présent :** association parent-enfant vérifiée et consultation des bulletins publiés ; portail élève.

**Manque :** vue parent multi-enfants complète, situation des frais, présences, annonces et notifications consenties. Ne jamais exposer un bulletin non publié.

**Critère de sortie :** un parent consulte uniquement les enfants qui lui sont officiellement associés et comprend les informations sans assistance.

## 4. Benchmark concurrentiel public

### Solutions observées

| Solution | Positionnement public | Fonctions mises en avant | Prix public observé |
|---|---|---|---|
| Scolaby RDC | ERP scolaire multi-cycles, adapté aux filières et à la monnaie RDC | 47+ modules annoncés, cycles maternelle à université, finances FC, RH/paie, communication, discipline, services, IA, import et portails | Gratuit jusqu'à 10 élèves ; offres payantes affichées par cycle et capacité, facturation trimestrielle |
| School Hub DRC | Plateforme mobile-first pour écoles RDC | Élèves, import Excel/CSV, notes, bulletins, présence, horaires, personnel, Mobile Money, comptabilité, messagerie, rappels, PWA hors-ligne, sauvegardes | 15 USD/mois Standard ; 30 USD/mois Premium ; essai 72 h |
| Edu Manage Pro | Gestion scolaire et complexes en RDC | Élèves, inscriptions, enseignants, classes, notes, bulletins, EXETAT, frais, caisses, paie, discipline, bibliothèque, portails, horaires et présence | 30 USD/mois pour School Management ; 75 USD/mois pour complexes scolaires |
| EDUC RDC | Plateforme intégrée école/institut/université | Élèves, vie scolaire, cotation, bulletins, finances, Mobile Money, RH/paie, communication, bibliothèque et tableaux de bord | Prix non affiché sur la page consultée |

**Sources publiques :** Scolaby RDC (https://scolaby.com/rdc), School Hub DRC (https://schoolhubdrc.app/), Edu Manage Pro (https://www.edurdc.com/produits/school-management/ et https://www.edurdc.com/solutions/complexes-scolaires/), EDUC RDC (https://www.educrdc.com/).

**Précaution méthodologique :** les volumes de clients, notes, disponibilités, sécurité, mode hors ligne et modules annoncés par les éditeurs sont des déclarations commerciales. Ils ne sont pas validés par un test technique indépendant.

### Comparaison par capacité

| Capacité | EduNova observé | Concurrence annoncée | Écart concurrentiel |
|---|---|---|---|
| Dossiers élèves | CRUD et détection de doublons | CRUD, matricules, import/export | Import de masse et reprise de données manquants |
| Structure scolaire RDC | Années, classes, matières, options à différents niveaux | Modèles RDC, cycles/filières/options configurables chez plusieurs acteurs | Formaliser les cycles, options, coefficients et formats de bulletins RDC |
| Notes / bulletins | API riche, UI incomplète | Encodage, calcul, classement, proclamation et PDF annoncés | Parcours enseignant et publication visuelle à compléter |
| Présences | API et UI individuelle, ADMIN observé | Feuilles de présence par classe, horaires et conduite annoncés | Pointage collectif et accès enseignant sécurisé |
| Enseignant | Affectations et consultation | Notes, présence, emploi du temps, communication | Principal écart fonctionnel d'EduNova |
| Parent / élève | Portails limités et contrôlés | Notes, bulletins, présences, factures, messagerie annoncés | Enrichir le portail parent sans sacrifier la confidentialité |
| Finance | Frais et paiements, multi-devise | Mobile Money, paiements partiels, échéanciers, dépenses, comptabilité, relances | Intégration opérateur, rapprochement, dépenses et comptabilité à étudier |
| Reporting | Dashboard direction avec indicateurs clés | Rapports avancés, tableaux consolidés, suivi du décrochage | Exports et rapports opérationnels à compléter |
| Offline | Pas d'écriture hors ligne identifiée | PWA et consultation hors ligne annoncées par concurrents | Forte faiblesse dans les zones de connectivité irrégulière |
| RH / services annexes | Non identifié | RH/paie, discipline, bibliothèque, transport, cantine, internat, infirmerie | Différencier le MVP : ne pas construire tout cela avant le cœur |
| IA | Fonctions API pédagogiques | Assistant IA et analyses annoncés chez certains acteurs | Différenciation possible si IA explicable, validée et strictement autorisée |
| Sécurité | RBAC, isolation tenant, 2FA, migrations et contrôles CI présents ; correctif enseignant en cours | Isolation, audit, sauvegardes et chiffrement annoncés | Faire de la sécurité une preuve documentée, pas une formule marketing |

## 5. Positionnement recommandé

Ne pas tenter de rivaliser immédiatement sur le nombre de modules. Scolaby affiche une couverture très large et School Hub/Edu Manage Pro couvrent déjà une grande partie des besoins administratifs, pédagogiques et financiers annoncés.

Le positionnement le plus crédible à court terme :

**EduNova — gestion scolaire fiable, traçable et simple pour les écoles de RDC.**

Trois axes de différenciation à démontrer :
1. **Fiabilité académique :** affectations, saisie, contrôles, délibérations et bulletins versionnés avec historique.
2. **Finance contrôlable :** USD/CDF séparés, reçus, corrections compensatoires, rapprochement et piste d'audit.
3. **Sécurité exploitable :** multi-tenant testé, périmètres par affectation, 2FA, restauration testée et contrôle des téléchargements.

La différenciation doit être visible dans une démonstration réelle et dans des preuves : temps pour inscrire une classe, temps pour encoder les présences, taux d'erreurs de caisse, temps de publication des bulletins, et reprise après coupure réseau.

## 6. Priorisation proposée

### P0 — rendre le cœur fiable
- Finaliser la PR #29 et vérifier les tests d'autorisation.
- Construire l'interface de gestion des affectations enseignants.
- Construire la saisie collective des présences.
- Construire la saisie et validation des notes par enseignant.
- Tester le cycle complet délibération → bulletin → portail.
- Vérifier paiements, corrections, devises, reçus et idempotence.
- Définir sauvegarde, restauration, RPO/RTO et protection des données des mineurs.

### P1 — rendre l'adoption viable
- Import CSV/XLSX avec aperçu, validation, rapport d'erreurs et idempotence.
- Assistant d'onboarding établissement.
- Portail parent enrichi : enfants, bulletins publiés, présences et situation financière autorisée.
- États UI homogènes, recherche/filtres et parcours mobile.
- Tests E2E avec administrateur, enseignant, caissier, parent et élève.
- Tests de terrain sur téléphones Android d'entrée de gamme et réseau faible.

### P2 — différenciation et extensions
- Consultation hors ligne limitée, puis brouillons locaux sécurisés après analyse de menace.
- Notifications SMS/e-mail/WhatsApp après validation des coûts, consentements et fournisseurs.
- Rapprochement Mobile Money après intégration opérateur réelle et vérification des webhooks.
- Rapports de direction et analyses IA explicables.
- RH, discipline, bibliothèque, transport et cantine seulement après validation de la demande client.

## 7. Conditions avant lancement commercial

EduNova ne doit pas être présenté comme prêt à déployer largement avant :
- CI verte sur les branches fusionnées et tests E2E des parcours critiques ;
- démonstration réelle de l'isolation multi-tenant et des permissions ;
- test de restauration depuis une sauvegarde ;
- politique de conservation et de gestion des données des mineurs validée ;
- parcours complet et utilisable sur mobile ;
- pilote auprès de plusieurs établissements représentatifs ;
- preuve de valeur mesurée sur les tâches quotidiennes ;
- modèle de support, onboarding, tarification et coût d'exploitation par établissement.

## 8. Décision de produit

La meilleure prochaine livraison n'est pas un module supplémentaire. C'est un **MVP de bout en bout** qui relie :
1. établissement et année scolaire ;
2. élève et inscription ;
3. classe et affectation enseignant ;
4. présence et notes ;
5. délibération et bulletin ;
6. frais et paiement ;
7. portail parent/élève.

Une école doit pouvoir réaliser ce parcours sans Excel parallèle, sans saisie répétée et sans contourner les permissions. Une fois ce flux stable sur un pilote réel, les modules annexes deviennent des extensions mesurables plutôt que des promesses.
