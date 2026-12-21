# Audit fonctionnel strict et simulations d’usage — 20 décembre 2026

> **Instantané historique.** L’état a été actualisé après les corrections dans le [suivi sécurité et UX du 21 décembre](../security/audit-securite-ux-suivi-2026-12-21.md), qui fait foi pour les validations récentes.

## Conclusion exécutive

EduNova possède déjà un socle métier conséquent : gestion des élèves, années et périodes, classes, affectations, présence, résultats et délibérations, frais et paiements, paie, RH, secrétariat, portails, configuration de l’établissement et actions guidées par l’assistant.

Cet audit ne permet toutefois pas de déclarer le logiciel prêt pour un déploiement général en production. La suite backend comporte six tests en échec, les parcours réels par rôle ne sont pas couverts de bout en bout dans le navigateur, et PostgreSQL n’a pas été exercé contre un serveur PostgreSQL réel. Plusieurs écarts d’usage sont aussi confirmés : présence enseignant absente de son interface, présence parent non affichée, annonces sans écran de gestion et import ancien logiciel limité aux élèves.

**Verdict strict : feu vert pour poursuivre un pilote local accompagné; pas de preuve suffisante pour une mise en service générale.** Les défauts identifiés ne signifient pas tous que le code métier est cassé : le rapport distingue les fonctions présentes, les écrans manquants, les tests devenus obsolètes et les validations non faites.

## Périmètre et sûreté des essais

- Travail réalisé sur l’arbre local `E:\EduNova-dev`, branche `dev/edunova-completion-2026-12-14`, HEAD `84210f6`.
- Audit du code actuel, des routes, des permissions, des écrans et des règles métier. Aucun accès à une production ni utilisation de données de clients.
- Les tests backend utilisent leurs bases temporaires/en mémoire. Les scénarios Playwright qui créent un compte ou se connectent avec un compte réel étaient désactivés (`EDUNOVA_E2E_ALLOW_MUTATIONS=false`).
- Contrôle local en lecture seule : l’interface `/login` répond HTTP 200 et l’API `/health` répond `{"status":"ok","application":"EduNova"}`. Cela confirme la disponibilité locale, pas l’identité du processus API, de sa base ni de sa version exacte.
- Le dépôt contient des modifications de travail préexistantes. Elles ont été conservées; aucun commit, push, redémarrage de service ou changement de données persistantes n’a été effectué.

## Résultats des vérifications exécutées

| Vérification | Résultat | Portée réelle |
|---|---:|---|
| Tests frontend Vitest | **345 réussis**, 72 fichiers | Tests composants et services; pas des parcours client complets avec API réelle. |
| Build frontend | **Réussi** | La compilation et le bundle sont produits. |
| E2E Playwright non mutatifs | **8 réussis, 3 ignorés** | Connexion affichée, navigation inscription, validations et contrôles UX. Création de tenant, connexion réelle et rejet login réellement envoyé non exécutés. |
| Suite backend complète | **1 963 réussis, 6 échoués**, 1 969 collectés | Suite locale complète; deux avertissements de dépréciation FastAPI/Starlette. Les six échecs sont analysés ci-dessous. |
| PostgreSQL réel | **Non exécuté** | Les tests PostgreSQL présents valident la traduction SQL et la génération du schéma, pas les requêtes contre un serveur PostgreSQL. |
| Production / charge / reprise | **Non exécuté** | Aucun tenant de production, serveur dédié, sauvegarde ou scénario de restauration n’a été fourni. |

Les E2E ignorés sont volontairement exclus du résultat « réussi » : ils écrivent des comptes dans la base et touchent la limite anti-abus. Le test navigateur E2E couvre principalement la connexion; il ne prouve pas un parcours complet de gestion scolaire.

## Échecs backend — analyse sans maquillage

Les six échecs du run sont :

1. **Trois tests de promotion** envoient `deliberation_id`, alors que le contrat actuel requiert `annual_review_id` (`src/presentation/api/schemas/student_assignment.py`). Pydantic arrête ces requêtes en **422 avant d’atteindre la règle métier**. Le parcours actuel d’annual review validée puis promotion est couvert par `tests/integration/test_annual_reviews_http.py` et passe dans le même run. Le test d’isolation d’affectation inter-tenant doit quand même être remis au contrat actuel pour vérifier réellement le garde-fou de tenant.
2. **Un test de liste d’élèves** compare la réponse de création détaillée à `/students`, qui renvoie volontairement un résumé (`StudentSummaryResponse`). Les champs personnels se consultent sur la fiche individuelle. Le test doit vérifier le tenant et les identifiants attendus sans exiger que la liste divulgue tous les champs de santé/famille.
3. **Un test de profil d’établissement** attend `null` pour un tenant sans profil personnalisé. Le dépôt renvoie désormais un profil de départ construit à partir du nom du tenant; le test doit vérifier que le profil du tenant A n’apparaît pas chez le tenant B, et non imposer l’absence de profil par défaut.
4. **Un test unitaire du dépôt profil** crée à la main une ancienne table sans `platform_name`, `primary_color` et `accent_color`, alors que le dépôt actuel lit et écrit ces champs de marque.

**Interprétation :** les échecs ne démontrent pas six pannes métier. Ils démontrent que plusieurs tests ne suivent plus les contrats actuels; cela laisse aussi des trous de vérification, surtout pour certaines frontières tenant. Une suite rouge reste une dette de qualité et ne doit pas être présentée comme une certification complète.

## Parcours simulés comme clients exigeants

Les statuts indiquent ce qui a réellement été prouvé : **tests** = tests frontend/backend existants passés dans les suites; **code** = cohérence relue dans les implémentations, sans parcours E2E réel; **écart** = lacune fonctionnelle ou d’interface observée; **non prouvé** = nécessite une instance ou une action que la session n’a pas exécutée.

| # | Profil et scénario | Résultat strict |
|---:|---|---|
| 1 | **Fondateur** crée un établissement et son tenant, puis son compte administrateur | Code et tests backend présents; création navigateur réelle ignorée. **Non prouvé de bout en bout.** |
| 2 | **Utilisateur multi-tenant** ouvre sa session et sélectionne le bon établissement | Résolution du tenant et contrôles de membership présents; tests unitaires/API. **Pas d’E2E réel de sélection de tenant.** |
| 3 | **Administrateur** ouvre une route d’un portail sans les permissions requises | Les gardes frontend et backend existent; les tests d’autorisation font partie du run. **À compléter par des essais navigateur sur chaque rôle.** |
| 4 | **Direction** renseigne le nom, le logo et les couleurs de son établissement | Formulaire tenant-scopé et audit des modifications présents; affichage du logo dans certains PDF. **Code et composants couverts, pas de test de navigation complet.** |
| 5 | **Direction** configure l’année, les périodes, les catalogues, les classes et l’emploi du temps | Parcours de configuration, classes et timetable disponibles; validations métier présentes. **Code/tests; recette complète école non exécutée.** |
| 6 | **Secrétariat** crée un élève avec ses informations personnelles et familiales | Création et fiche individuelle distinguent résumé et détail. Les données familiales et médicales sont sensibles. **Code/tests; politique d’accès et de conservation à valider avant production.** |
| 7 | **Secrétariat** importe un CSV valide avec aperçu, doublons et erreurs par ligne | Prévisualisation sans écriture, contrôle et confirmation avant import; limite de 2 000 élèves par fichier. **Parcours disponible et tests présents.** |
| 8 | **École migrante** importe une colonne ou un module absent d’EduNova | L’import refuse les colonnes inconnues; il n’existe pas d’écran de correspondance vers un champ personnalisé, ni d’import guidé complet parents/classes/inscriptions/soldes. **Bloqué pour les données non reconnues.** |
| 9 | **Secrétariat** inscrit un élève dans une classe et change son statut | Affectations annuelles, états et validations tenant sont présents. **Code/tests; parcours browser multi-écran non exécuté.** |
| 10 | **Direction** affecte un enseignant à une classe et une matière | Affectations enseignant/classe/année servent le portail professeur et les contrôles d’accès. **Code/tests.** |
| 11 | **Enseignant affecté** relève la présence de sa classe | L’API roster et pointage collectif accepte un enseignant affecté. La page `/app/attendance` est cependant réservée à `ADMIN`/`DIRECTION`; le professeur n’a pas son parcours de présence dans son portail. **Écart d’interface confirmé.** |
| 12 | **Enseignant non affecté** tente de lire ou marquer une autre classe | Le use case vérifie l’affectation avant d’autoriser le professeur. **Contrôle serveur présent; scénario inter-tenant/affectation à maintenir à jour dans les tests HTTP.** |
| 13 | **Enseignant** saisit les résultats de sa matière et de sa période | Portail et assistant peuvent enregistrer une **moyenne par matière/période**. Pas de carnet complet de notes d’interrogations, pondérations et calcul de moyenne dans l’écran enseignant. **Fonction utilisable, périmètre limité.** |
| 14 | **Direction** valide un dossier, prépare une revue annuelle et promeut l’élève | Workflow versionné et contrôlé présent; le scénario annuel valide → promotion passe dans les tests d’intégration. **Tests backend; pas E2E navigateur complet.** |
| 15 | **École** active le calcul par compétences et tente une délibération | La configuration sait enregistrer ce mode, mais la validation/délibération par compétences est explicitement non livrée. **Ne pas promettre ce parcours aux écoles concernées.** |
| 16 | **Élève** consulte période, résultats, présence, bulletin officiel et frais | Le portail affiche ces éléments et permet le téléchargement du bulletin publié. **Composants/services testés; aucune session réelle d’élève exécutée.** |
| 17 | **Parent** consulte plusieurs enfants, les frais et les bulletins | Association parent-enfant, frais et bulletins sont visibles; demandes de documents intégrées. **Composants/services testés.** |
| 18 | **Parent** veut voir la présence de son enfant | Une route API parent pour la présence existe; l’écran `ParentPortalPage` ne la charge ni ne l’affiche. **Donnée accessible côté API mais absente du parcours parent.** |
| 19 | **Direction** crée un frais pour une classe et l’affecte à tous les élèves concernés | Le catalogue permet la cible classe et l’action « Publier et attribuer »; les affectations sont historisées et tenant-scopées. **Fonction codée; notifications email/SMS/push déclenchées par cette action non prouvées.** |
| 20 | **Parent/élève** apprend qu’un frais vient d’être créé | Le solde apparaît dans le portail après chargement; aucune action de paiement n’est proposée dans ces portails. La remise en espèces est saisie par un rôle finance. **Consultation disponible; notification sortante et paiement portail absents/non prouvés.** |
| 21 | **Caissier** enregistre un versement partiel puis le solde | Montant borné par le reste, idempotence, devise du frais et calcul de statut présents. **Code et tests; pas de transaction navigateur de recette.** |
| 22 | **Caissier** encaisse le solde final | Le statut peut passer en ordre selon le total encaissé/exonéré. **Code/tests.** |
| 23 | **Comptable** corrige un encaissement ou exonère un frais | Contre-écriture, motif et révocation d’exonération présents, actions protégées par rôle. **Code/tests.** |
| 24 | **Direction** filtre et exporte l’état des frais | Le PDF accepte année, période, classe, frais, statut, devise et matricule; affiche matricule, dû, payé, exonéré, reste, nom/logo (si défini) et ID tenant. **Correspond au besoin PDF demandé.** |
| 25 | **RH/Direction** crée et publie un cycle de paie au net saisi pour la période | Saisie manuelle du net par employé, brouillon, publication, historique, fiches et registre PDF. **Parcours codé/tests de composants.** |
| 26 | **Caissier** verse une paie en plusieurs tranches et corrige une remise erronée | Versements espèces, idempotence, statut partiel/en ordre et contre-écriture avec motif. **Code/tests.** |
| 27 | **Administrateur** invite un personnel et lui ouvre les bons modules | Le système produit un jeton à communiquer; l’envoi automatique d’invitation n’est pas intégré au parcours RH observé. **Fonction utilisable mais friction d’onboarding importante.** |
| 28 | **Employé** demande un congé; direction traite la demande | Écrans et routes RH présents pour demande/gestion. **Code/tests; pas d’E2E d’approbation de congé.** |
| 29 | **Parent/élève** demande un document; secrétariat l’affecte et le traite | API, demande de document et workflow secrétariat présents. **Code/components; réception et clôture en conditions navigateur non simulées.** |
| 30 | **Direction** publie une annonce à l’établissement | Création, publication et archivage sont exposés par l’API communications. Aucun écran d’annonce trouvé dans le frontend. **Écran utilisateur manquant; aucun canal de notification de masse vérifié.** |
| 31 | **Utilisateur** demande à l’assistant de créer un objet scolaire ou financier | Catalogue d’actions guidées avec questions/champs et contrôle de permissions présent pour plusieurs cas. **Bonne base, couverture partielle; tous les modules et workflows ne sont pas guidés.** |
| 32 | **Établissement** ajoute un champ/module qui ne correspond pas au modèle standard | Modules personnalisés tenant-scopés présents, mais pas de correspondance générale entre import source et champs personnalisés des entités centrales. **Partiel; ne remplace pas une passerelle de migration.** |
| 33 | **Utilisateur** perd le réseau pendant une saisie | Une file locale de présence existe, mais les parcours de conflit, relecture, appareils partagés et reprise de connexion ne sont pas certifiés par E2E. **Résilience non prouvée.** |
| 34 | **Exploitant** démarre EduNova sur PostgreSQL vide puis met à jour une version | Le schéma initial est généré depuis la chaîne SQLite. En présence de `schema_migrations`, le démarrage exige la version exacte `090` et échoue sinon; aucune migration PostgreSQL progressive n’est prouvée dans cette session. **Gate de mise en service.** |

## Constats prioritaires et critères d’acceptation

### P0 — Prouver PostgreSQL et les mises à niveau avant production

`postgresql_database.py` initialise un schéma vierge à partir de DDL converti. Si `schema_migrations` existe, le code vérifie une version égale à `090` et s’arrête sur toute autre version. Les tests actuels couvrent le traducteur SQL et le DDL généré, pas un vrai PostgreSQL. Ce constat n’affirme pas que la base échoue; il signifie que son fonctionnement, les contraintes converties, les transactions, les performances et la mise à niveau ne sont pas certifiés.

**Acceptation :** CI avec PostgreSQL éphémère; exécuter au minimum inscription/tenant, isolation, élèves, présences, revue annuelle, frais/paiements, paie et PDFs; puis appliquer une version de schéma suivante sur une base versionnée et vérifier redémarrage, intégrité et conservation des données.

### P1 — Compléter les parcours quotidiens des rôles

1. **Présence enseignant :** ajouter au portail professeur un accès direct « Faire l’appel » avec liste de classe, date/période, validation et reprise des erreurs. L’API autorise déjà les enseignants affectés, mais l’écran de présence les filtre.
2. **Portail parent :** afficher présence/absences et état de chargement/indisponibilité depuis la route déjà disponible.
3. **Communications :** livrer un écran annonces, audience, aperçu, publication, archivage et preuve de livraison. Distinguer publication dans le portail et envoi email/SMS/push réellement fourni par les intégrations.
4. **Enseignant :** décider si la saisie d’une moyenne de période suffit. Si l’école attend un carnet de notes, ajouter évaluations, poids, calcul, verrouillage après validation et journal de correction.
5. **Assistant :** couvrir les tâches répétitives de chaque module ou afficher clairement les actions non disponibles. Garder les mêmes gardes de permission que l’API; l’action présence doit être disponible aux enseignants affectés dans son parcours dédié.
6. **Onboarding du personnel :** fournir un lien d’invitation à usage contrôlé, expiration, renvoi/révocation et suivi d’acceptation, au lieu d’un jeton à transmettre manuellement sans suivi de livraison.

### P1 — Finir la passerelle de migration promise

L’import actuel est un bon import élève : aperçu, validation, détection de doublons, erreurs isolées et confirmation. Il n’accepte pas les colonnes inconnues et n’importe pas les responsables, inscriptions, classes ou soldes.

**Acceptation :** assistant de correspondance source → champs EduNova; proposition de champ personnalisé pour données non reconnues; modèles par objet; aperçu lié par identifiant source; erreurs corrigeables; idempotence; rapport de rapprochement des dossiers et montants; import d’historique sur demande; période parallèle avec comparaison et validation d’école. Chaque phase doit pouvoir être annulée ou rejouée sans double import.

### P1 — Remettre la suite de tests en cohérence

Mettre à jour les six tests obsolètes pour qu’ils exercent les contrats actuels au lieu d’échouer avant les règles ciblées : payload de promotion avec revue annuelle, assertion de résumé élève, profil par défaut tenant-scopé, schéma de test du dépôt de branding. Pour les tests censés vérifier l’isolation, vérifier explicitement qu’aucune donnée du tenant A ne traverse vers B. Puis obtenir une suite backend verte sans réduire les contrôles métier.

### P2 — Gouvernance des données et recette de terrain

- Les champs de santé familiale doivent rester facultatifs et accessibles uniquement aux personnes qui en ont besoin. Définir visibilité, motif de collecte, export, durée de conservation et suppression; ne pas les exposer par défaut dans les listes ou portails.
- Mesurer les écrans importants avec des comptes de chaque rôle, téléphones modestes, réseau lent/interrompu, grand établissement, impressions PDF et erreurs API.
- Tester quotas, journaux d’audit, sauvegarde/restauration, rotation des secrets, expirations d’invitations et reprise après incident sur une préproduction isolée.

## Ce qui fonctionne bien dans les règles observées

- Les règles centrales prennent généralement le tenant actif comme entrée et limitent les vues parent/élève à des liens établis.
- Les frais sont assignables à une classe; paiements partiels, statut du reste, exonérations et corrections disposent de règles et d’un historique.
- Le rapport des frais reprend les filtres et champs demandés, dont le matricule, l’identifiant du tenant et le logo configuré.
- La paie suit le choix exprimé : net manuel par période, paiements en espèces, paiements partiels et fiches/registre PDF. Elle ne prétend pas calculer automatiquement les retenues salariales.
- Les politiques de notation sont versionnées et les décisions académiques contrôlent les versions des dossiers. Le mode compétences non livré est signalé au lieu de produire une délibération trompeuse.
- L’interface propose déjà un parcours d’accès au portail professeur et les contrôles UX de connexion passent aux largeurs mobile/tablette/ordinateur dans les E2E non mutatifs.

## Fichiers de référence principaux

- Permissions et routes UI : `frontend/src/features/auth/permissions.ts`, `frontend/src/app/router/routes.tsx`.
- Présence et affectation enseignant : `src/presentation/api/routes/attendance.py`, `src/academic/application/use_cases/record_class_attendance.py`.
- Portails : `frontend/src/features/teachers/TeacherPortalPage.tsx`, `frontend/src/features/parents/ParentPortalPage.tsx`, `frontend/src/features/students/pages/StudentPortalPage/StudentPortalPage.tsx`.
- Import élève : `src/presentation/api/routes/students.py`, `src/academic/application/use_cases/student_import.py`.
- Frais, PDF et paie : `src/presentation/api/routes/billing.py`, `src/presentation/api/routes/payroll.py`, `frontend/src/features/finance/FeeCatalogPanel.tsx`.
- Annonces : `src/presentation/api/routes/communications.py`; aucun écran correspondant n’a été trouvé dans `frontend/src`.
- PostgreSQL : `src/infrastructure/persistence/postgresql_database.py`, `src/infrastructure/persistence/postgresql_schema.py`, `tests/unit/infrastructure/persistence/test_postgresql_database.py`, `tests/unit/infrastructure/persistence/test_postgresql_schema.py`.
