# EduNova — Analyse produit, fonctionnelle, marché et utilisabilité

**Version :** 0.1 — cadrage initial  
**Date :** 8 décembre 2026  
**Référence technique :** main à 0cfcaeb20b028250d8d6626fbcee333ca72c070c  
**Périmètre :** RDC d’abord, avec Kinshasa comme zone de validation initiale  
**Statut :** analyse documentaire, inspection du code et benchmark public ; recherche terrain non encore réalisée

---

## 1. Synthèse exécutive

EduNova possède déjà un socle technique sérieux : SaaS multi-tenant, séparation des domaines, authentification JWT, sélection d’établissement, MFA/TOTP, contrôle d’accès serveur, modules académiques et financiers, historique de certaines opérations, portails parent et élève, et fonctions IA pédagogiques.

Mais la maturité du socle technique ne doit pas être confondue avec la maturité d’un produit commercial prêt à être déployé dans des écoles. L’inspection du code révèle des écarts entre les capacités backend, les écrans réellement disponibles, les rôles autorisés et les besoins opérationnels visibles chez les concurrents.

Le marché congolais est vaste, mais l’adoption dépendra moins du nombre national d’élèves que de la capacité d’EduNova à résoudre des tâches quotidiennes sans imposer une infrastructure coûteuse : inscriptions, import des listes, pointage collectif, encodage des notes, bulletins, frais, reçus, communication et assistance.

**Orientation produit à tester :** commencer par des établissements privés et confessionnels de Kinshasa disposant d’un secrétariat et d’une comptabilité identifiables, puis élargir vers d’autres provinces après validation de la connectivité, de l’assistance et de la synchronisation hors ligne. Cette orientation est une hypothèse de segmentation, pas une décision commerciale définitive.

### Constats majeurs

1. **Socle :** architecture et sécurité multi-tenant déjà structurées ; les tests CI constituent un bon garde-fou, mais ne remplacent pas les tests métier en école.
2. **Parcours académiques :** élèves, classes, inscriptions, années, calendriers, périodes, présences, dossiers académiques, délibérations et bulletins existent à des degrés différents.
3. **Portails :** parent et élève disposent déjà d’API et d’écrans. Le portail enseignant reste limité à l’affichage des affectations.
4. **Opérations :** l’import massif, le pointage collectif réellement optimisé, les communications et l’intégration de paiements externes ne sont pas démontrés comme parcours prêts à l’emploi.
5. **Africa-first :** l’application signale elle-même que les données scolaires de l’élève ne sont pas disponibles hors ligne. C’est un écart important face aux contraintes réseau documentées.
6. **Utilisabilité :** la refonte CSS et les icônes SVG améliorent la cohérence visuelle, mais aucun test utilisateur modéré ni audit navigateur complet n’a encore validé l’expérience réelle.
7. **Documentation :** certaines spécifications fonctionnelles contiennent des statuts obsolètes et doivent être réconciliées avec le code courant avant d’être utilisées comme source de vérité.

---

## 2. Méthode et limites

### Sources inspectées

- README et architecture du dépôt.
- Spécification fonctionnelle DDD mise à jour.
- Glossaire métier, registre des décisions, décisions 46 à 50.
- Registre des contradictions et questions ouvertes.
- Contrats métier V1 et audits techniques/base de données.
- Routes FastAPI, permissions frontend, écrans React et services associés.
- Informations publiques du Ministère, de la Banque mondiale, de l’ARPTC et pages commerciales de solutions concurrentes.

### Ce que cette analyse permet d’affirmer

- La présence d’un écran, d’un endpoint ou d’un cas d’usage dans le code.
- Les rôles déclarés dans certaines dépendances de routes.
- Les écarts visibles entre le frontend, le backend et la documentation.
- Les besoins que les concurrents mettent publiquement en avant.
- Les contraintes nationales rapportées par des sources institutionnelles.

### Ce qu’elle ne permet pas encore d’affirmer

- Que chaque parcours fonctionne de bout en bout avec de vraies écoles.
- Que les enseignants, parents et comptables comprennent spontanément les écrans.
- Que les écoles paieront un prix donné.
- Que les concurrents ont réellement toutes les capacités annoncées sur leurs sites.
- Que la synchronisation hors ligne, les sauvegardes et la restauration ont été validées en conditions de terrain.

Aucun test utilisateur terrain n’a été effectué dans cette phase. Les recommandations d’utilisabilité ci-dessous sont des hypothèses à valider, pas des résultats d’observation.

---

## 3. État fonctionnel « As-Is » observé dans le dépôt

### 3.1 Identité, accès et établissements

| Capacité | État observé dans le code | Point à vérifier |
|---|---|---|
| Inscription d’un établissement | Endpoint et écran présents | Vérifier le parcours complet de première configuration |
| Connexion / déconnexion / refresh JWT | Implémentés | Tester expiration, révocation et reconnexion sur réseau instable |
| Sélection multi-tenant | Endpoint et écran présents | Tester les comptes multi-écoles et les memberships suspendues |
| MFA/TOTP | Endpoint, écran et anti-rejeu documentés | Vérifier récupération de compte et rotation des secrets |
| RBAC serveur | Dépendances de rôles présentes | Réconcilier matrice frontend/backend et tester chaque rôle |
| Profil établissement | Domaine et routes backend présents | Aucun écran de configuration n’apparaît dans le routeur frontend inspecté |

### 3.2 Domaine académique

| Capacité | État observé | Point à vérifier |
|---|---|---|
| Élèves | Liste, création, détail, modification API | Formulaire de création limité à prénom, nom et e-mail ; vérifier matricule, téléphone et import |
| Classes et matières | Consultation des classes, affectation de matières, catalogue | Vérifier options, sections, salles et règles de capacité |
| Années et calendriers | API et écrans de configuration présents | Tester les cycles d’ouverture/clôture et les cas de changement d’année |
| Inscriptions / affectations | Écran de gestion des années, affectations et promotions | Le parcours regroupe plusieurs tâches ; mesurer sa compréhension |
| Présences | API de roster, saisie, correction et statistiques | L’écran observé paraît centré sur un élève ; vérifier le pointage collectif par classe |
| Dossiers académiques | API de création, validation et correction | Vérifier le parcours complet d’un enseignant et les contrôles d’autorisation |
| Délibérations | Use cases et routes présents | Valider les règles officielles, les seuils et les cas de notes manquantes |
| Bulletins | Préparation, publication, correction versionnée et PDF | Vérifier les formats réellement exigés par les écoles et autorités |
| Affectations enseignants | API de gestion et consultation | Le portail enseignant affiche surtout les affectations ; les tâches quotidiennes restent à couvrir |

### 3.3 Finance

Les routes backend couvrent notamment les frais, charges, paiements enregistrés, reçus, arriérés, rappels, corrections et catalogue de frais. Les devises USD et CDF sont explicitement distinctes.

**Écart produit à traiter :** l’enregistrement interne d’un paiement n’est pas équivalent à une intégration de paiement mobile. Les paiements externes, leurs webhooks, leur rapprochement et la gestion des erreurs doivent rester un chantier séparé et sécurisé.

### 3.4 Portails et IA

- **Parent :** association parent-enfant contrôlée côté serveur, consultation des bulletins publiés et synthèse IA pédagogique.
- **Élève :** profil, périodes, résultats, présences et bulletins PDF.
- **Enseignant :** consultation des affectations ; le parcours d’encodage des notes, de pointage et de communication n’est pas exposé dans le portail inspecté.
- **IA :** suggestions d’appréciations, diagnostic de risque et synthèse parent. Les résultats doivent rester explicables, révisables et soumis à une décision humaine. L’IA ne doit jamais décider seule d’une promotion, d’une sanction ou d’une opération financière.

### 3.5 Écarts entre documentation et code

La spécification DDD mise à jour contient encore des mentions indiquant que les portails parent et élève, les années scolaires ou certaines fonctions académiques seraient « à implémenter ». Le code courant contient déjà des routes et des écrans correspondants.

Cela ne prouve pas que toutes les fonctions sont achevées ; cela prouve que les statuts documentaires ne sont plus fiables sans réconciliation. Le prochain audit devra classer chaque capacité selon quatre niveaux distincts :

1. Décision métier ratifiée.
2. Code backend présent.
3. Interface frontend présente.
4. Parcours accepté par des utilisateurs et testé de bout en bout.

---

## 4. Acteurs et besoins opérationnels

| Persona | Objectifs quotidiens | Besoins prioritaires | Risque d’utilisabilité |
|---|---|---|---|
| Promoteur / propriétaire | Contrôler l’activité et les résultats | Vue synthétique, coûts, rapports, audit | Indicateurs trop techniques ou incomplets |
| Direction / préfet | Piloter l’école | Années, classes, inscriptions, notes, bulletins, personnel | Multiplication des écrans et validations |
| Secrétariat | Gérer les dossiers | Recherche rapide, import, matricules, doublons, réinscriptions | Saisie répétitive et erreurs d’identité |
| Comptable | Suivre les frais et soldes | Barèmes, paiements partiels, reçus, arriérés, rapprochement | Confusion entre USD et CDF ou opérations non réconciliées |
| Caissier | Encaisser et justifier | Saisie rapide, reçu immédiat, historique | Double saisie et erreurs de montant |
| Enseignant | Gérer ses classes | Listes de classe, présences, notes, appréciations | Interface trop administrative ou trop dense |
| Parent | Suivre son enfant | Bulletins, absences, frais, messages et notifications | Difficulté d’accès, coût data, compte non associé |
| Élève | Consulter sa scolarité | Résultats, bulletins, présences, calendrier | Accès mobile, confidentialité et simplicité |
| Support / administrateur plateforme | Aider et sécuriser les écoles | Diagnostic, journaux, sauvegarde, gestion des tenants | Intervention trop technique ou manque de traçabilité |

---

## 5. Exigences fonctionnelles du produit cible

Priorisation initiale proposée : P0 = indispensable pour un pilote exploitable ; P1 = important pour l’adoption ; P2 = différenciation et extension. Cette priorisation devra être validée avec les écoles pilotes.

### P0 — Exploitation quotidienne

| ID | Exigence | Critère d’acceptation synthétique |
|---|---|---|
| EF-P0-01 | Onboarding d’établissement guidé | Une direction configure identité, niveaux, année, calendrier, classes et rôles sans assistance technique obligatoire |
| EF-P0-02 | Gestion des utilisateurs et rôles | Chaque membre voit uniquement les tâches et données autorisées par son rôle et son établissement |
| EF-P0-03 | Import de données élèves | Import CSV/XLSX avec aperçu, validation, détection de doublons, rapport d’erreurs et confirmation avant écriture |
| EF-P0-04 | Dossier élève complet | Identité, matricule, responsables autorisés, contacts, classe, statut et historique |
| EF-P0-05 | Inscriptions et réinscriptions | Création, affectation, transfert, promotion et historique sans écrasement des inscriptions antérieures |
| EF-P0-06 | Pointage collectif | Un enseignant ou agent autorisé sélectionne une classe et une date, marque rapidement les présences, puis corrige avec motif et audit |
| EF-P0-07 | Notes et évaluations | Saisie par classe/matière/période, validation, versionnement et contrôle des droits |
| EF-P0-08 | Délibération et bulletin | Génération selon une politique versionnée, validation humaine, publication officielle, PDF et correction versionnée |
| EF-P0-09 | Gestion financière | Frais configurables, paiements partiels, reçus, soldes et arriérés, avec USD et CDF séparés |
| EF-P0-10 | Exports et sauvegarde | Export exploitable des données autorisées et procédure de restauration testée |
| EF-P0-11 | Portail parent | Enfants associés, bulletins publiés, présences et informations financières autorisées |
| EF-P0-12 | Portail enseignant opérationnel | Affectations, classes, pointage et encodage des notes selon les permissions |
| EF-P0-13 | États et reprise | Chaque écran gère chargement, absence de données, erreur, expiration de session et réessai compréhensible |

### P1 — Adoption et continuité

| ID | Exigence | Critère d’acceptation synthétique |
|---|---|---|
| EF-P1-01 | Mode réseau dégradé | Les tâches autorisées peuvent être préparées hors ligne, mises en file et synchronisées sans doublon |
| EF-P1-02 | Résolution de conflits | L’utilisateur voit les conflits de synchronisation et choisit une résolution traçable ; aucune écriture silencieuse |
| EF-P1-03 | Notifications | Préférences par utilisateur, canaux configurables, statut d’envoi et absence de données sensibles dans les messages |
| EF-P1-04 | Communication école-famille | Messages ou annonces ciblés, consentement et contrôle de l’identité du destinataire |
| EF-P1-05 | Emplois du temps | Affectation classe/enseignant/salle avec détection de conflits |
| EF-P1-06 | Formation intégrée | Aide contextuelle, tutoriels par rôle et parcours de première utilisation |
| EF-P1-07 | Recherche et pagination | Recherche serveur, filtres persistants, pagination et actions groupées pour les grandes écoles |
| EF-P1-08 | Paiement numérique | Intégration d’un prestataire local après validation contractuelle, signature webhook, idempotence et rapprochement |

### P2 — Différenciation et écosystème

- Analytique de performance et gouvernance multi-écoles.
- Dossier scolaire portable avec partage explicite et vérifiable.
- Applications mobiles natives si les usages et les coûts le justifient.
- API partenaires, webhooks et connecteurs LMS.
- IA pédagogique avec transparence, contrôle humain et journalisation des usages.

---

## 6. Exigences non fonctionnelles

| Domaine | Exigence cible | Vérification attendue |
|---|---|---|
| Sécurité | Isolation tenant à toutes les couches, moindre privilège, MFA des comptes privilégiés | Tests négatifs cross-tenant et matrice RBAC automatisée |
| Confidentialité | Minimisation, finalités explicites, durée de conservation, droits d’accès/correction | Revue juridique et registre des traitements |
| Protection des mineurs | Accès parent vérifié, comptes élève supervisés selon le cadre applicable, absence de profilage opaque | Tests d’autorisation et revue de conformité |
| Résilience | Pas de perte silencieuse en cas de coupure réseau ou de courant | Tests de panne, reprise et synchronisation |
| Performance | Pages principales utilisables sur appareils modestes et réseau lent | Mesures sur Android bas/milieu de gamme et profil 3G simulé |
| Disponibilité | Sauvegardes, restauration, surveillance et procédures d’incident | Exercices de restauration chronométrés |
| Accessibilité | Navigation clavier, focus visible, contrastes, libellés et retours d’erreur accessibles | Audit WCAG 2.2 AA ciblé |
| Localisation | Français clair, dates locales, montants explicites USD/CDF, formats imprimables | Tests avec utilisateurs congolais |
| Exploitabilité | Journal d’audit, corrélation, support et diagnostic sans divulgation de données sensibles | Revue logs et scénario de support |

---

## 7. Marché RDC — taille, contexte et implications produit

### 7.1 Ordres de grandeur

Le rapport d’activités du Ministère de l’Éducation Nationale et Nouvelle Citoyenneté couvrant juin 2024 à février 2025 indique environ :

- 29,13 millions d’élèves dans les établissements publics et privés ;
- 124 416 établissements scolaires ;
- 1,25 million d’enseignants ;
- 1 053 052 salles de classe.

Ces chiffres décrivent l’ampleur du système éducatif, pas le marché immédiatement adressable d’un SaaS payant. Il faut isoler les établissements privés ou autonomes, leur budget numérique, leur taille, leur connectivité et leur pouvoir de décision.

Le rapport statistique plus ancien 2019-2020 indiquait environ 17 % d’écoles privées. Ce chiffre historique ne doit pas être appliqué mécaniquement au total actuel pour calculer un TAM.

### 7.2 Connectivité et équipement

La Banque mondiale décrit une forte disparité de préparation numérique entre provinces et entre zones urbaines et rurales. Son évaluation indique notamment que seule une faible part des écoles publiques étudiées dispose de l’électricité ; la couverture mobile ne garantit pas une connexion data utilisable et le coût des données reste une contrainte.

**Conséquences de conception :**
- application légère, peu de requêtes et peu de médias ;
- écrans utilisables sur Android et sur ordinateur ;
- saisie différée avec file locale et synchronisation contrôlée ;
- indicateur de connectivité et de synchronisation visible ;
- sauvegarde locale temporaire chiffrée et politique d’expiration ;
- aucune perte silencieuse et aucun doublon lors des reprises.

### 7.3 Paiements et monnaies

Les rapports ARPTC montrent la progression de l’internet mobile et l’importance des services de monnaie mobile en RDC. Cela rend pertinente l’étude d’intégrations M-Pesa, Airtel Money et Orange Money, mais ne prouve pas qu’un prestataire donné soit immédiatement intégrable à EduNova.

La comptabilité doit conserver USD et CDF comme unités distinctes. Une conversion doit être une opération explicite, datée, autorisée et auditée, jamais un affichage trompeur d’un solde fusionné.

### 7.4 Segmentation à valider

| Segment | Intérêt potentiel | Conditions de validation |
|---|---|---|
| Écoles privées de taille moyenne à Kinshasa | Décision locale, besoin de suivi administratif et financier | Budget, volume d’élèves, équipement, processus actuels |
| Complexes scolaires multi-cycles | Besoin de gérer plusieurs niveaux et règles | Complexité académique, autonomie des sites, rôles |
| Écoles confessionnelles / réseaux | Possibilité de standardiser plusieurs établissements | Gouvernance, déploiement multi-tenant, support central |
| Établissements en province | Besoin de continuité avec réseau instable | Électricité, appareils, support local et fonctionnement hors ligne |
| Écoles publiques | Impact potentiel élevé, mais processus d’achat et de gouvernance spécifiques | Marchés publics, autorisations, connectivité, budget et interopérabilité |

**Hypothèse de lancement :** 2 à 3 écoles pilotes privées de Kinshasa, différentes par taille et maturité numérique. Ne pas étendre la commercialisation nationale avant d’avoir démontré l’onboarding, la migration des données, la continuité réseau et la valeur financière.

---

## 8. Benchmark concurrentiel public

Les éléments ci-dessous sont issus des pages publiques des fournisseurs. Ils décrivent leur positionnement marketing et leurs tarifs annoncés, pas une validation indépendante de la qualité réelle du produit ou de leur base clients.

| Solution | Positionnement public | Fonctions mises en avant | Prix public observé |
|---|---|---|---|
| Ardoise | Produit conçu pour la RDC et l’Afrique francophone | Élèves, notes, bulletins RDC, présences, frais, reçus, fonctionnement hors ligne, installation et formation | Offre d’entrée annoncée à 25 USD/mois en équivalent annuel ; offre Prime annoncée à 49,17 USD/mois en équivalent annuel |
| School Hub DRC | Plateforme congolaise mobile-first | Élèves, import Excel/CSV, notes, bulletins, présences, horaires, mobile money, portail parent, PWA/offline revendiqué | Standard 15 USD/mois ; Premium 30 USD/mois |
| Edu Manage Pro | Suite de gestion scolaire RDC | Inscriptions, enseignants, classes, notes, bulletins, EXETAT, comptabilité, paie, caisse, discipline, bibliothèque, portails et communication | 30 USD/mois affichés |
| Scolaria | Solution RDC avec accompagnement terrain | Nomenclature locale, bulletins, présence, notes, fonctionnement hors ligne, installation et formation | Première année annoncée offerte ; tarif récurrent non clairement affiché dans la page consultée |
| E-School B | Application basée à Kinshasa | Gestion scolaire, analytique, communication, emplois du temps, finance, portail parent, application mobile, formation sur place | Pas de prix public identifié dans la page consultée |
| SCHOOL RDC AP | Application de gestion scolaire RDC | Élèves, frais, présences, notes, bulletins PDF, communication parent, bibliothèque, archives | Pas de prix public identifié dans la page consultée |\n| Scolaby RDC | Plateforme multi-cycles et groupes scolaires | Import universel, finances en FC, portails parents/élèves, IA, gestion multi-établissements | Tarification affichée par plafond d’apprenants ; grille complète à vérifier avant comparaison chiffrée |

### Enseignements concurrentiels

1. Les fonctions « élèves + notes + bulletins + présences + frais » sont désormais le socle attendu, pas une différenciation suffisante.
2. L’import des registres et la migration initiale des données sont des arguments commerciaux récurrents.
3. Le mode hors ligne ou dégradé est explicitement utilisé comme argument de vente.
4. La formation sur place et l’accompagnement du démarrage sont des composantes de l’offre, pas de simples options techniques.
5. Les prix publics consultés affichent notamment 15 à 30 USD/mois chez School Hub DRC, 30 USD/mois chez Edu Manage Pro, et 300 à 590 USD/an chez Ardoise selon les plans. Les périmètres et périodicités diffèrent ; ces tarifs ne sont pas directement comparables sans intégrer installation, import, formation, support et limites d’usage.
6. EduNova doit comparer la valeur totale : abonnement + installation + import + formation + support + connectivité + terminaux. Un prix mensuel seul ne suffit pas.

---

## 9. Audit heuristique d’utilisabilité — première passe

### 9.1 Points déjà positifs dans le code

- Navigation protégée par rôles et parcours d’accueil adaptés à plusieurs profils.
- Gestion des états de chargement, d’erreur et de réessai sur plusieurs écrans.
- Libellés de formulaires, retours de validation et certains attributs ARIA.
- Tableaux avec défilement horizontal sur petits écrans.
- Styles responsive et prise en compte de prefers-reduced-motion.
- Remplacement des emojis par des SVG sur les composants d’interface audités dans la branche de refonte.

### 9.2 Frictions et risques identifiés

| ID | Observation | Impact utilisateur | Priorité |
|---|---|---|---|
| UX-01 | Portail enseignant limité à la consultation des affectations | L’enseignant ne peut pas accomplir ses tâches quotidiennes depuis son espace | P0 |
| UX-02 | Portail parent centré sur les bulletins et leur synthèse IA | Les parents ne disposent pas d’une vue unifiée des présences, frais et communications | P1 |
| UX-03 | Le portail élève indique explicitement que les données ne sont pas stockées hors ligne | Perte de continuité dès que le réseau tombe | P0 |
| UX-04 | Formulaire de création d’élève très court et sans import massif visible | Migration d’un registre existant potentiellement lente et risquée | P0 |
| UX-05 | Le formulaire de présence sélectionne un seul élève, une classe, une année, une période, une date et un statut avant chaque enregistrement ; l’API expose pourtant un endpoint de roster de classe | Le pointage individuel peut devenir très lent pour une classe entière ; concevoir et tester un appel collectif | P0 |
| UX-06 | Plusieurs écrans d’administration regroupent de nombreuses opérations | Charge cognitive, erreurs de séquence et difficulté pour un utilisateur peu formé | P1 |
| UX-07 | Les filtres de la liste d’élèves sont appliqués côté client après chargement de la liste | Scalabilité et temps de chargement à mesurer sur les grandes écoles | P1 |
| UX-08 | La matrice frontend et les dépendances backend ne sont pas parfaitement alignées pour la consultation des élèves | Risque de refus inattendu ou d’accès trop large selon le canal utilisé | P0 |
| UX-09 | L’aide et le parcours d’onboarding métier ne sont pas visibles comme un système transversal | Dépendance au support humain pour la première utilisation | P1 |
| UX-10 | Les écrans n’ont pas encore été validés sur de vrais appareils et avec des utilisateurs | La qualité visuelle du CSS ne démontre pas la facilité d’usage | P0 |\n| UX-11 | Le collage du code 2FA déclenche une soumission à partir d’un gestionnaire qui peut lire l’ancien état React avant que le nouvel état soit appliqué | Risque de rejet du premier collage et d’incompréhension lors de la connexion | P1 |\n| UX-12 | Le champ 2FA référence un identifiant aria-describedby qui n’est pas attribué au message d’erreur observé | Annonce d’erreur potentiellement absente ou incorrecte pour les lecteurs d’écran | P1 |\n| UX-13 | La sélection d’un tenant unique déclenche une mise à jour d’état pendant le rendu du composant | Risque de rendu difficile à maintenir ; initialiser l’état ou utiliser un effet contrôlé | P1 |

### 9.3 Parcours à simplifier

- **Secrétariat :** importer une liste, prévisualiser les erreurs, résoudre les doublons, confirmer, affecter en lot.
- **Enseignant :** choisir sa classe, voir le roster, marquer présent/absent/en retard en quelques interactions, sauvegarder et recevoir un accusé clair.
- **Comptabilité :** sélectionner un élève, voir les obligations par devise, saisir un paiement partiel, générer un reçu, vérifier le solde.
- **Direction :** voir les tâches à faire, les anomalies, les validations en attente et les indicateurs de l’établissement.
- **Parent :** ouvrir son espace, choisir un enfant, consulter bulletin, présence et situation financière sans devoir comprendre la structure interne de l’ERP.

### 9.4 Principes UX recommandés

- Une tâche principale par écran, les actions secondaires restant visibles mais discrètes.
- Des libellés métier concrets plutôt que des termes techniques.
- Des formulaires courts avec progression et sauvegarde de brouillon.
- Des valeurs par défaut sûres, sans action irréversible implicite.
- Des listes paginées, recherchables et utilisables avec de gros volumes.
- Des confirmations pour les opérations sensibles, avec motif pour les corrections.
- Un état de synchronisation visible et compréhensible.
- Des montants USD et CDF affichés séparément, avec devise toujours visible.
- Des documents PDF conçus pour l’impression et la lecture sur téléphone.

---

## 10. Sécurité, confidentialité et conformité

Le Code du Numérique congolais, ordonnance-loi n° 23/010 du 13 mars 2023, prévoit des obligations relatives aux données personnelles. L’article 219 inclut notamment la limitation des accès aux données au besoin de la fonction et l’exigence de tenir les données pertinentes à jour. L’article 247 prévoit des conditions de consentement du titulaire de la responsabilité parentale pour certains traitements liés aux services directs de la société de l’information destinés aux mineurs.

Le Sénat a adopté en novembre 2026 une proposition de modification du Code du Numérique portant notamment sur la protection des mineurs. Les sources consultées indiquent que le texte devait poursuivre la procédure législative à l’Assemblée nationale. Il ne faut donc pas traiter cette proposition comme une loi définitivement promulguée sans vérification officielle ultérieure.

### Mesures produit à préparer

- registre des données collectées, finalités, accès, conservation et suppression ;
- minimisation des données personnelles des élèves ;
- association parent-enfant vérifiable et révocable ;
- journal des accès aux dossiers sensibles ;
- exports et corrections auditables ;
- politique de sauvegarde, restauration et notification d’incident ;
- revue juridique des consentements, transferts et hébergement des données ;
- séparation stricte des données de chaque établissement ;
- contrôle humain des recommandations IA et traçabilité de leur utilisation.

Cette section est une analyse produit et technique, pas un avis juridique.

---

## 11. Plan de recherche utilisateur et validation terrain

### 11.1 Échantillon pilote proposé

- 2 à 3 établissements de Kinshasa, de tailles différentes.
- Au minimum : 2 directions, 2 secrétaires, 2 comptables/caissiers, 4 enseignants, 4 parents et 2 élèves majeurs ou représentants autorisés selon le cadre de recherche.
- Inclure au moins un utilisateur peu à l’aise avec les outils numériques.
- Utiliser exclusivement des données fictives ou anonymisées pour les tests.

Cet échantillon sert à détecter les problèmes d’usage, pas à produire une estimation statistique nationale.

### 11.2 Scénarios de test

1. Créer et configurer un établissement.
2. Importer une liste d’élèves et résoudre les doublons.
3. Créer une année, un calendrier, une période et une classe.
4. Inscrire et affecter un élève.
5. Faire l’appel d’une classe entière.
6. Saisir et corriger une note.
7. Préparer, valider et publier un bulletin.
8. Enregistrer un paiement partiel et imprimer le reçu.
9. Associer un parent à un élève et vérifier les droits.
10. Consulter les données depuis un téléphone avec réseau faible, puis après une coupure.

### 11.3 Mesures

- taux de réussite sans assistance par tâche ;
- temps médian et 90e percentile par tâche ;
- nombre d’erreurs et de retours en arrière ;
- nombre de demandes d’aide ;
- taux de doublons ou d’échecs d’import ;
- réussite de synchronisation après coupure ;
- score SUS ou UMUX-Lite après usage ;
- rétention des utilisateurs actifs après 2 et 4 semaines.

### 11.4 Seuils initiaux à tester

- au moins 90 % de réussite sur les tâches P0 après formation courte ;
- aucune fuite de données entre établissements ;
- aucune perte silencieuse de saisie lors d’une coupure ;
- 100 % des paiements confirmés associés à un reçu ou à un état d’échec explicite ;
- score SUS cible de 75/100 ou plus, à interpréter avec les observations qualitatives.

Ces seuils sont des objectifs de validation proposés, pas des résultats déjà obtenus.

---

## 12. Backlog d’investigation prioritaire

| Ordre | Chantier | Résultat attendu |
|---|---|---|
| 1 | Réconcilier documentation, code et permissions | Matrice de vérité par fonctionnalité et rôle |
| 2 | Tester les parcours critiques de bout en bout | Preuves d’acceptation pour inscription, présence, finance et bulletin |
| 3 | Import et migration des données | Spécification d’import CSV/XLSX et traitement des doublons |
| 4 | Pointage collectif | Parcours enseignant optimisé par classe |
| 5 | Portail enseignant | Tâches de présence, notes et consultation des classes |
| 6 | Continuité hors ligne | Architecture de brouillons, file de synchronisation et conflits |
| 7 | Portail parent | Vue autorisée des résultats, présences et frais |
| 8 | Finance locale | Analyse des prestataires mobiles, rapprochement et coûts |
| 9 | Onboarding et support | Parcours d’installation, migration et formation par rôle |
| 10 | Étude de volonté de payer | Entretiens, offres test et seuil de conversion |

---

## 13. Décisions encore nécessaires

1. Quel segment exact constitue le premier pilote : écoles privées indépendantes, complexes scolaires ou réseaux confessionnels ?
2. Quels niveaux sont réellement commercialisables en V1 : primaire, secondaire inférieur et humanités, ou certains parcours seulement ?
3. Quelle personne dans l’école est responsable de l’import initial, de la qualité des données et de la formation ?
4. Le mode hors ligne doit-il couvrir seulement la consultation, ou aussi les écritures de présence, notes et paiements ?
5. Quel prestataire de paiement local sera étudié en premier, sans engager de contrat avant validation ?
6. Quel modèle de tarification sera testé : forfait par établissement, paliers par effectif, ou abonnement + services d’installation ?
7. Quel niveau de service et quel canal d’assistance peut réellement être tenu au lancement ?

Aucune de ces décisions ne doit être encodée arbitrairement dans le domaine métier.

---

## 14. Sources publiques

### Sources institutionnelles et réglementaires

- Ministère de l’Éducation Nationale et Nouvelle Citoyenneté, rapport d’activités juin 2024–février 2025 : https://edu-nc.gouv.cd/wp-content/uploads/2025/04/Bilan-et-perspectives_Rapport-Activites_Juin24-a-fev25_LD.pdf
- Banque mondiale, *An Assessment of Digital Readiness of Secondary Schools in the DRC*, septembre 2024 : https://thedocs.worldbank.org/en/doc/d3291c08f4b645fdc31be4908947ef6b-0140022025/related/5EDU-WP-5-An-Assessment-of-the-Digital-Readiness-of-Secondary-Schools-in-the-DRC.pdf
- ARPTC, observatoire du marché mobile T4 2025 : https://arptc.gouv.cd/app/uploads/2026/04/ARPTC_RAPPORT-T4-25_10-04-2026.pdf
- Code du Numérique, ordonnance-loi n° 23/010 du 13 mars 2023 : https://res.cloudinary.com/dnrljxeuv/image/upload/v1794726522/Code_du_Numerique_RDC_MEN_vjtquy.pdf
- ACP, adoption par le Sénat de la proposition de loi relative à la protection des mineurs, 25 novembre 2026 : https://acp.cd/nation/senat-adoption-dune-proposition-de-loi-protegeant-les-mineurs-sur-les-reseaux-sociaux/

### Benchmark concurrentiel

- Ardoise : https://myardoise.com/ et https://myardoise.com/tarifs/
- School Hub DRC : https://schoolhubdrc.app/logiciel-gestion-scolaire-rdc
- Edu Manage Pro : https://www.edurdc.com/produits/school-management/
- Scolaria : https://scolaria.io/
- E-School B : https://eschoolb.africa/
- SCHOOL RDC AP : https://www.schoolrdc.com/\n- Scolaby RDC : https://scolaby.com/rdc

---

## 15. Conclusion provisoire

EduNova ne doit pas chercher à gagner le marché par une accumulation de modules ou par l’IA seule. Les éléments concurrentiels publics montrent que le marché attend déjà la gestion complète de la scolarité, des bulletins locaux, des frais, des présences, du mobile et de l’accompagnement.

La priorité est de rendre irréprochables quelques opérations répétées chaque jour : importer les élèves, gérer les inscriptions, faire l’appel, saisir les notes, publier les bulletins et encaisser avec un reçu fiable. La sécurité multi-tenant et la traçabilité doivent rester des avantages structurels, invisibles quand tout va bien mais décisifs quand une erreur survient.

**Statut de cette version :** cadrage initial documenté. La validation terrain, l’analyse détaillée des workflows, la réconciliation exhaustive des décisions métier et la mesure réelle de l’utilisabilité restent à effectuer.
