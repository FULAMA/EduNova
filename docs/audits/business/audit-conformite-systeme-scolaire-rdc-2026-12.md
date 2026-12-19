# Audit de conformité métier EduNova — système scolaire RDC (15 décembre 2026)

## Périmètre et méthode

Audit du worktree courant `E:\EduNova-dev`, branche `dev/edunova-completion-2026-12-14`, HEAD observé `4c95abe63f4f694c122f0b62dbbd9de0d7223b2a`.

Lecture des entités, politiques, migrations 001–056, routes FastAPI, use cases, écrans React, navigation, tests et documentation métier. Les modifications non commitées déjà présentes ont été conservées. Aucun reset, aucune modification des bases historiques, aucun commit, push ou déploiement.

Les anciens rapports `functional-inventory.md`, `gaps-and-risks.md`, `user-journeys.md` et `prioritized-roadmap.md` portent une référence à un autre checkout (`E:\EduNova-projet`, HEAD `79d27c3)) et décrivent un état antérieur aux lots récents. Ils restent utiles comme historique, mais ne doivent plus être présentés comme un état vérifié du worktree actuel.

## 1. Référentiel scolaire congolais vérifié

Sources officielles consultées le 15/12/2026 :

- MINEDU-NC, « Structure et niveaux d’enseignement » : https://edu-nc.gouv.cd/niveaux
- MINEDU-NC, « Épreuves certificatives » : https://edu-nc.gouv.cd/epreuves-certificatives
- MINEDU-NC, Cadre d’Orientations Curriculaires (COC), édition institutionnelle : https://edu-nc.gouv.cd/documentation/cadre-dorientations-curriculaires-de-la-republique-democratique-du-congo/download
- MINEDU-NC, validation du COC le 18 juin 2026 : https://edu-nc.gouv.cd/actualites/validation-du-cadre-d-orientation-curriculaire-pour-une-reforme-du-systeme-educatif
- MINEDU-NC, calendrier scolaire 2026–2027 : https://edu-nc.gouv.cd/calendrier-scolaire

### Structure publiée par le ministère

| Niveau / parcours | Organisation indiquée par le ministère |
|---|---|
| Préscolaire | 1re, 2e et 3e maternelle |
| Éducation de base — primaire | 1re à 6e année |
| Cycle terminal de l’éducation de base (CTEB) | 7e et 8e années |
| Humanités générales | 4 années |
| Humanités techniques | 4 années |
| Humanités professionnelles | 3 années |

Examens certificatifs majeurs :
- ENAFEP à la fin de la 6e primaire ;
- TENASOSP à la fin de la 8e année / CTEB ;
- EXETAT en fin de parcours secondaire, avec des épreuves adaptées aux filières générales, techniques et professionnelles.

Le COC validé en juin 2026 demande un alignement explicite entre finalités, profils de sortie, domaines d’apprentissage, programmes, régimes pédagogiques/horaires, pratiques, évaluations et ressources. Il décrit notamment l’évaluation diagnostique, formative, sommative et certificative, ainsi que la rétroaction et la régulation. Il met en avant l’approche par compétences, l’inclusion et le plurilinguisme (langues nationales ou du milieu, français, anglais progressif).

Important : le COC est un cadre d’orientations validé en 2026. Il ne faut pas traiter chaque orientation comme une règle de calcul immédiatement applicable à toutes les écoles. Les programmes détaillés, textes réglementaires, calendriers et barèmes officiels applicables doivent rester des référentiels versionnés et vérifiables.

## 2. État actuel d’EduNova — faits observés

### Fondations existantes

- SaaS multi-tenant, adhésions et rôles par établissement, authentification, MFA/TOTP, contrôle d’accès.
- Fiche établissement limitée à l’identité et aux coordonnées (raison sociale, nom affiché, adresse, contacts, logo).
- Années scolaires, calendriers et périodes académiques ; les périodes sont rattachées à une année et un calendrier.
- Plusieurs calendriers académiques indépendants peuvent déjà exister dans un établissement.
- Classes, options, matières, coefficients et affectations matière-classe.
- Élèves, inscriptions annuelles, affectations élève-classe, transferts internes/externes et historique.
- Présences individuelles et saisie collective ; autorisation bureau ADMIN/DIRECTION et enseignant affecté.
- Affectations enseignants par classe/matière/année.
- Dossiers académiques versionnés, historique, résultats par matière, délibérations, bulletins à snapshot et PDF.
- Finance en CDF/USD, frais, charges, paiements idempotents, contre-passations, reçus et rôles financiers.
- Portails élève/parent, IA pédagogique, communications et emploi du temps avec couverture fonctionnelle inégale.

### Limites de modélisation scolaire

1. `AcademicClass` ne contient que `id`, `tenant_id`, `name`, `active`. Une classe ne référence pas un niveau, cycle, année de progression, filière ou référentiel officiel. Le nom libre peut afficher « 7e année » ou « 2e humanités », mais le système ne sait pas ce que cela signifie.
2. `AcademicOption` est un catalogue de nom/code. Il ne modélise pas un parcours ou une filière complète, ni ses années, prérequis, disciplines ou certifications.
3. `Subject` et `ClassSubject` modélisent les matières et coefficients. Aucun curriculum versionné, domaine d’apprentissage, compétence, progression, volume horaire ou référentiel de programme n’est présent.
4. `AcademicPolicy` a des valeurs fixes par défaut (échelle 20, passage 10, seuil matière 8, maximum 2 matières échouées, arrondi 2 décimales). `SubjectResult` valide également les moyennes sur 20. Ces choix sont globaux dans le domaine et ne sont pas des paramètres propres à l’établissement, au cycle ou à l’année.
5. Le dossier académique stocke une moyenne unique par matière et période. Il ne représente pas encore les interrogations, devoirs, examens, évaluations formatives, grilles de compétences ou pondérations d’évaluations multiples.
6. La délibération applique une règle de passage déterministe fondée sur la moyenne et le nombre de matières échouées. Ce mécanisme ne suffit pas à exprimer toutes les règles d’un cycle, d’une filière, d’une école ou d’un régime de certification.
7. Le calendrier est relativement flexible, mais les années scolaires sont limitées à une seule année ACTIVE par tenant. Cette contrainte devra être réévaluée si des parcours indépendants doivent fonctionner sur des années différentes dans le même établissement.
8. La fiche établissement n’expose pas de configuration pédagogique. Le parcours de mise en service demande année, calendrier, période, classes, matières et options, mais ne demande pas quel modèle scolaire l’école applique.
9. Le produit permet des classes et options personnalisées en nom, mais pas une personnalisation métier complète : les règles sous-jacentes restent codées dans les politiques et le modèle de notes.
10. L’émission de certains documents et plusieurs workflows restent plus avancés en backend qu’en interface. La complexité du menu et des parcours est répartie entre modules sans véritable expérience guidée par rôle et tâche.

## 3. Verdict de conformité

**EduNova est une base ERP scolaire multi-tenant prometteuse, mais il n’est pas encore pleinement conforme au modèle scolaire congolais actuel ni suffisamment personnalisable pour prétendre couvrir de manière uniforme tous les établissements.**

Il sait stocker des noms de classes/options et plusieurs calendriers ; cela ne signifie pas qu’il comprend les cycles, filières, certifications ou politiques d’évaluation. Le risque principal est de donner une apparence de conformité au moyen de libellés libres alors que les règles métier restent figées.

### Écarts majeurs

- Le CTEB (7e–8e) doit être représenté explicitement, sans le confondre avec un simple « secondaire inférieur » générique.
- Le préscolaire doit être pris en charge comme parcours à part entière, avec des modalités d’évaluation potentiellement différentes.
- Les humanités générales, techniques et professionnelles doivent être représentables ; la durée de trois ans des parcours professionnels doit être configurable.
- Les examens ENAFEP, TENASOSP et EXETAT doivent être associés aux niveaux/parcours appropriés comme références de certification, sans prétendre les administrer officiellement en l’absence d’intégration.
- Les évaluations formatives, sommatives, certificatives et par compétences ne peuvent pas être réduites à une moyenne unique par matière.
- Les barèmes, seuils, coefficients, règles de passage et modèles de bulletin doivent être configurables et versionnés, avec historique des règles utilisées.
- Les horaires, langues d’apprentissage et programmes doivent pouvoir être adaptés à un référentiel national ou à une politique interne autorisée.

## 4. Décisions produit et architecture prises

Ces décisions sont des orientations d’architecture pour les prochaines tranches. Elles n’impliquent pas de migration immédiate ni de réécriture non vérifiée des données existantes.

### D1 — Personnalisation par établissement, principe non négociable

Chaque établissement possède sa propre configuration pédagogique. Aucun nouveau module métier ne doit imposer un cycle, une option, une période, une échelle de notation ou une règle de passage codée en dur.

### D2 — Référentiels nationaux comme modèles, pas comme contraintes irréversibles

EduNova proposera un modèle de structure « RDC — référentiel 2026 » versionné et daté. L’école pourra :
- l’adopter tel quel ;
- le copier puis l’adapter ;
- construire sa propre structure ;
- mettre à jour une nouvelle version sans altérer rétroactivement les années scolaires déjà clôturées.

Les valeurs nationales proposées doivent être sourcées et leur statut (officiel, orientation, exemple) clairement indiqué.

### D3 — Séparer structure scolaire et classes concrètes

Ne pas confondre :
- niveau/année de progression (ex. 7e année CTEB) ;
- cycle/parcours (ex. éducation de base) ;
- filière/option (ex. humanités techniques, option particulière) ;
- classe/groupe concret (ex. 7e année A, 7e année B) ;
- affectation annuelle d’un élève à un groupe.

Les classes actuelles doivent être conservées et migrées de façon additive ; leurs liens de structure peuvent rester provisoirement non renseignés jusqu’à classification par l’école.

### D4 — Politique académique configurable et versionnée

Les paramètres d’évaluation et de délibération doivent être rattachés à un périmètre explicite (structure, cycle, niveau ou année selon la règle) et figés par version pour les dossiers et bulletins produits. Pas de changement silencieux d’une règle qui recalculerait les résultats historiques.

### D5 — Distinguer évaluations et résultats de période

Un modèle d’évaluations (diagnostique, formative, sommative, certificative, compétence/rubrique) doit être conçu séparément du résultat consolidé de matière. La consolidation doit être explicite, traçable et déterministe ; les notes finales ne doivent jamais être inventées par une IA.

### D6 — Référentiels de matières et programmes versionnés

Les matières, domaines, compétences, volumes horaires et coefficients sont liés à une structure/version de programme. Les changements d’un programme n’altèrent pas les résultats antérieurs.

### D7 — Compatibilité et autonomie

Chaque école reste autonome. Les intégrations inter-modules doivent utiliser des contrats stables, versionnés, et être activées selon les droits et modules souscrits. Une école ne doit pas perdre ses données si elle désactive un module.

### D8 — UX guidée par tâches, non par la quantité de modules

L’interface doit masquer les fonctions non utilisées, guider la configuration initiale, fournir des valeurs par défaut explicites, offrir des actions en masse, des recherches rapides, des états vides utiles et des parcours courts. Les rôles voient les tâches qu’ils doivent accomplir, pas toute la complexité de l’ERP.

## 5. Priorités de réalisation

### P0 — Fondations de personnalisation (avant d'étendre le cahier de notes)

1. Modèle tenant-scoped de structure scolaire et ses versions.
2. Niveaux, cycles, parcours/filières et niveaux de progression configurables.
3. Modèle RDC 2026 prêt à copier, sans imposer ce modèle à toutes les écoles.
4. Lien facultatif entre classe concrète et niveau de progression.
5. Assistant de configuration guidé qui explique les choix et montre les impacts.

### P1 — Paramètres pédagogiques

6. Politiques de notation par périmètre, avec échelle, seuils, précision, modes (numérique/compétences/hybride) et dates d’effet.
7. Versionner les règles de calcul, délibération et bulletins ; snapshots immuables.
8. Vérifier les contraintes SQL et validations de domaine pour enlever les bornes codées en dur sans casser l’historique.

### P2 — Évaluations et pédagogie

9. Évaluations multiples avec types, barèmes, poids, dates et compétences ciblées.
10. Grilles de maîtrise configurables (ex. maîtrisée, en cours, non acquise) et rétroaction/remédiation.
11. Résultats de période consolidés, justifiables et approuvés.
12. Cahier de notes enseignant et validation Direction, selon affectations.

### P3 — Parcours et opérations quotidiennes

13. Promotion basée sur les règles configurées et les certifications/prérequis appropriés.
14. Bulletins personnalisables (logo, mentions, colonnes, langues, signatures, appréciations) avec version de modèle.
15. Emploi du temps, présences, inscriptions, finance et communication reliés à la structure sans dupliquer les référentiels.

### P4 — Ergonomie et résilience

16. Accueil et navigation personnalisés par rôle et modules actifs.
17. Import/export Excel/CSV avec prévisualisation, erreurs compréhensibles et annulation contrôlée.
18. Mode faible connectivité et brouillons hors ligne après stabilisation des workflows critiques.
19. Audit UX avec secrétaires/agents de bureau, enseignants, directions et parents d’écoles pilotes.

## 6. Garde-fous d'implémentation

- Ne jamais réécrire les anciennes bases `edunova.db` / `edunova_dev.db`.
- Ne jamais modifier `main`, ni écraser les changements non committés.
- Migrations uniquement additives, rétrocompatibles, testées sur bases temporaires.
- Ne pas attribuer automatiquement un niveau scolaire aux classes existantes à partir de leur nom.
- Ne pas appliquer une nouvelle politique de notation à des dossiers déjà ouverts/clôturés sans version explicite.
- Ne pas activer un profil national ou des règles de passage sans validation explicite de l'établissement.
- Ne pas utiliser l'IA pour décider du passage, de l'exclusion, du classement officiel ou de la certification d'un élève.
- Aucune prétention de conformité légale totale : vérifier les arrêtés, programmes détaillés et textes applicables avant de figer une règle réglementaire.

## Conclusion de chef de projet

Le prochain lot ne doit pas être « ajouter encore des formulaires ». Il doit construire la couche de configuration scolaire tenant-scoped qui rendra les autres modules réellement adaptables.

L’ordre retenu est : structure scolaire configurable → politique académique versionnée → évaluations flexibles → cahier de notes → validation/bulletins → optimisation UX et hors-ligne. C’est le chemin qui évite de construire un ERP volumineux mais rigide.

## 7.1. Première tranche P0 livrée — migration 057

Le socle de persistance a été ajouté après l'audit, sans toucher aux bases historiques :

- `academic_structure_profiles` : profils tenant-scoped, versionnés et à états DRAFT / ACTIVE / ARCHIVED ; un seul profil actif par établissement.
- `academic_structure_nodes` : hiérarchie flexible de cycles, parcours et niveaux de progression, avec code, libellé, ordre, durée facultative, référence officielle et statut de référence (OFFICIAL / ORIENTATION / EXAMPLE / CUSTOM).
- `academic_class_structure_assignments` : rattachement facultatif et tenant-scoped d'une classe existante à un niveau d'un profil.
- Les anciennes classes restent non classifiées après migration ; aucune déduction à partir du nom n'est effectuée.
- Une structure active/archivée est protégée contre la modification de ses nœuds ; une structure archivée ne peut pas être réactivée. Une activation exige au moins un niveau de progression.
- Les nœuds parents doivent appartenir au même profil ; une classe ne peut être liée qu'à un nœud de type GRADE du profil choisi.

Validation au moment de cette mise à jour :
- tests de migration : 117 réussis ;
- tests dédiés à la migration 057 : 6 réussis ;
- Ruff sur les deux nouveaux fichiers : réussi ;
- `git diff --check` sur les deux nouveaux fichiers : réussi.

Cette livraison est le socle de données, pas encore l'expérience complète : le catalogue de modèle RDC, les cas d'usage, les routes API, l'écran d'édition et l'assistant de configuration restent à implémenter et valider. Ne pas présenter le Lot P0 comme terminé.

## 7.2. Lot P0 — première tranche fonctionnelle (15 décembre 2026)

### Backend livré
- Contrat de repository et cas d'usage de gestion des structures.
- Modèle de référence RDC `RDC_2026`, version `2026.1`, copié dans un profil appartenant à l'établissement (jamais utilisé comme référentiel mutable partagé).
- Modèle initial : préscolaire (3 années), éducation de base (primaire 1–6 et CTEB 7–8), secondaire avec humanités générales et techniques (4 années) et professionnelles (3 années). Total : 30 nœuds cycles/parcours/niveaux.
- API tenant-scoped : liste/détail, création à partir du modèle ou vide, ajout de cycles/parcours/niveaux, activation/archivage, rattachement facultatif des classes et consultation des rattachements.
- Contrôles : rôles ADMIN/DIRECTION pour consultation, ADMIN pour créer/modifier/activer/archiver ; validation hiérarchique ; classe et niveau doivent appartenir au même établissement et au même profil ; activation unique par établissement ; structure active non modifiable.

### Frontend livré
- Section « Structure scolaire » intégrée à l'assistant de mise en service.
- Choix explicite entre modèle RDC modifiable et structure entièrement personnalisée.
- Ajout guidé de cycles, parcours et niveaux.
- Activation contrôlée et rattachement facultatif des classes aux niveaux.
- La progression de mise en service ne considère plus la configuration académique comme prête tant qu'une structure n'est pas active.

### Limites connues / prochaine tranche
- Le modèle RDC est un point de départ versionné et annoté ; chaque établissement peut l'adapter en brouillon avant activation.
- Une structure activée est immuable ; pour changer la structure, créer une nouvelle version/profil, puis organiser la transition après archivage de l'ancien profil.
- L'édition/suppression d'un nœud en brouillon, l'historique de changements, les aperçus de transition et les rattachements en masse restent à construire.
- Les règles d'évaluation, coefficients, périodes, bulletins et délibérations ne sont pas encore pilotés par cette structure ; c'est le Lot P1.

### Validation après implémentation
- Tests migration + setup + API structures : 128 réussis.
- Frontend setup : 4 tests réussis.
- TypeScript `tsc -b` : réussi.
- Vite production build : réussi (807 modules transformés).
- Oxlint sur les fichiers frontend concernés : 0 warning / 0 erreur.
- Ruff sur les fichiers Python concernés : réussi.


### 7.3. Finalisation de l'édition des brouillons (15 décembre 2026)

La seconde tranche P0 ajoute :
- Modification des propriétés d'un nœud de structure tant que le profil est en brouillon.
- Suppression d'un nœud de brouillon, bloquée automatiquement lorsqu'il possède des enfants ou des rattachements.
- Immutabilité vérifiée côté application et côté base de données pour les structures actives/archivées.
- Validation de compatibilité hiérarchique lorsqu'un nœud change de parent ou de type.
- Conservation des références, durées et métadonnées lors de la modification d'un élément du modèle RDC.
- Sélection stable du brouillon en cours d'édition, même lorsqu'une autre structure est déjà active.
- Les classes déjà rattachées ne sont plus proposées comme nouvelles affectations, ce qui évite les doublons dans le parcours normal.

### 7.4. Validation de la finalisation P0
- Backend ciblé (structures, assistant de configuration et migrations) : **130 tests réussis**.
- Frontend complet : **239 tests réussis sur 49 fichiers**.
- TypeScript : `tsc -b` réussi.
- Oxlint : 0 avertissement / 0 erreur sur les 140 fichiers du frontend.
- Build Vite production : réussi.
- Ruff : réussi sur les fichiers backend modifiés.
- Aucune migration supplémentaire ; la migration additive `057` reste la seule migration du socle structurel.


### 7.5. État de l'environnement de développement
- Le frontend local répond sur `http://127.0.0.1:5173`.
- L'API locale sur le port `8017` répond à `/health`, mais son document OpenAPI observé ne contient pas encore les routes `/academic-structures`. Le processus propriétaire du port n'est pas accessible dans la session de travail ; il n'a donc pas été arrêté ni remplacé.
- Une application FastAPI construite directement depuis le checkout courant expose bien les 8 routes de structure dans OpenAPI ; les tests HTTP d'intégration exécutés sur cette application passent.
- Avant une démonstration utilisateur, redémarrer explicitement l'API depuis `E:\\EduNova-dev` avec `EDUNOVA_DATABASE_PATH=E:\\EduNova-dev\\.local-data\\edunova-dev.sqlite3`. Ne pas démarrer l'API avec la valeur par défaut `edunova.db`.


## 8. Lot P1 — première fondation des politiques académiques (15 décembre 2026)

### 8.1. Modèle versionné livré — migration additive 058

La migration 058 ajoute `academic_policy_profiles`, sans modifier les notes, dossiers, délibérations ou bulletins existants.

Une politique appartient à un seul établissement et possède :
- un périmètre : école, niveau de progression ou année scolaire ;
- une version incrémentale par périmètre ;
- un mode : numérique, compétences ou hybride ;
- pour les modes numérique/hybride : échelle, moyenne de passage, seuil matière, nombre maximal de matières échouées et précision d'arrondi ;
- pour le mode compétences : niveaux de maîtrise ordonnés, sans échelle numérique obligatoire ;
- une période d'effet facultative ;
- un cycle de vie BROUILLON → ACTIVE → ARCHIVÉE.

Une seule politique peut être active à la fois pour un périmètre donné. Les politiques actives et archivées sont immuables. Le remplacement se fait en archivant l'ancienne version puis en activant un nouveau brouillon. Une politique archivée ne peut pas être réactivée.

Les références de périmètre sont contrôlées en base : un niveau doit appartenir à une structure active du même tenant ; une année scolaire doit appartenir au même tenant. Les autorisations API permettent la consultation à ADMIN/DIRECTION et la création/activation/archivage à ADMIN.

### 8.2. API livrée
- `GET /academic-policies`
- `GET /academic-policies/{profile_id}`
- `POST /academic-policies`
- `POST /academic-policies/{profile_id}/activate`
- `POST /academic-policies/{profile_id}/archive`

### 8.3. Limite explicite de la première fondation
La première tranche stockait et protégeait les règles sans les appliquer aux calculs. La tranche suivante a maintenant relié les nouvelles créations de dossiers et la saisie numérique à une politique figée. La délibération, les bulletins et la consolidation restent à adapter.

### 8.4. Validation
- Tests backend structures + politiques + migrations : **130 réussis**.
- Tests frontend : **239 réussis sur 49 fichiers**.
- TypeScript : réussi.
- Oxlint : 0 avertissement / 0 erreur sur 140 fichiers.
- Build Vite : réussi.
- Ruff sur les fichiers Python de la tranche : réussi.
- OpenAPI généré depuis le checkout courant : 5 routes politiques (liste, détail, création, activation, archivage) présentes.
- Les tests utilisent des bases temporaires en mémoire après correction de l'override ; l'incident de la première exécution, qui a appliqué 058 à `edunova.db`, est documenté en section 8.5.


### 8.5. Incident de test — migration appliquée à `edunova.db`

Une première exécution des tests API a révélé qu'une dépendance de politique n'était pas remplacée par le conteneur de test. La résolution de cette dépendance a initialisé le conteneur global sur la base par défaut `edunova.db` et y a appliqué la migration additive 058.

Contrôle effectué ensuite en lecture seule :
- `edunova.db` contient maintenant la migration 058 et la nouvelle table `academic_policy_profiles`.
- Cette table contient **0 ligne**.
- Les tables existantes `academic_structure_profiles`, `academic_structure_nodes`, `student_academic_records` et `subject_results` contiennent chacune 0 ligne dans cette base.
- Aucune donnée métier existante n'a été modifiée par la migration 058 ; elle ajoute uniquement la table, ses index et ses triggers.
- `.local-data/edunova-dev.sqlite3` reste à la migration 057 ; `edunova_dev.db` est absent.

L'override manquant a été ajouté à `create_app` et les tests sont maintenant verts. Aucune tentative de rollback destructif n'a été faite. **La base historique `edunova.db` a donc bien reçu une modification de schéma additive non prévue ; elle n'est plus strictement inchangée.** Pour la suite, les tests doivent toujours fournir un conteneur explicitement isolé et contrôler la destination de la base avant toute initialisation.


### 8.6. Résolution et snapshot des politiques dans les dossiers (15 décembre 2026)

La migration additive `059` ajoute au dossier académique l'échelle de notation, l'identifiant/version de politique et le snapshot JSON. Les dossiers préexistants conservent l'échelle historique de 20 et n'ont pas été réécrits.

À la création d'un dossier, le système résout la politique active à la date de début de la période selon l'ordre strict : **niveau de la classe > année scolaire > école**. Le rattachement classe/niveau doit appartenir à la structure active du même établissement. Les politiques hors période d'effet sont ignorées. En l'absence de politique applicable, le dossier reçoit explicitement `LEGACY_DEFAULT` (échelle 20, passage 10, seuil matière 8, maximum 2 matières échouées).

Le snapshot est ensuite conservé pendant la saisie et les corrections de version. La base bloque les changements de l'échelle, de l'identifiant/version et du snapshot après insertion ; elle vérifie également que la politique référencée appartient au même tenant et à la même version. Une politique activée ou remplacée après création ne change donc pas les dossiers déjà ouverts.

La saisie numérique accepte l'échelle configurée (par exemple 100) et refuse toute note qui la dépasse. Le mode `COMPETENCY` ne permet pas la saisie numérique et la validation du dossier reste bloquée jusqu'à la livraison du registre de compétences ; les évaluations par compétences ne sont donc pas présentées comme opérationnelles. Le mode `HYBRID` conserve les seuils numériques et les niveaux de compétences dans le snapshot, mais le workflow des compétences reste à construire.

Validation ciblée après cette tranche : **161 tests backend réussis** (dossiers, politiques, structures, use case de saisie et migrations), Ruff et compilation Python réussis. Les tests couvrent la priorité niveau/année/école, l'immutabilité d'un snapshot après remplacement de politique, et les échelles personnalisées. Deux avertissements de dépendances tierces FastAPI/Starlette restent sans échec de test.

Reste à faire : intégrer les snapshots dans les moteurs de délibération et de bulletins, construire l'interface simple de configuration des politiques, puis tester les règles de promotion et de certification sans automatiser de décision officielle.


### 8.7. Délibération et bulletin liés au snapshot de politique (15 décembre 2026)

La migration additive `060` ajoute à chaque délibération l'échelle, l'identifiant/version de politique et le snapshot JSON. La préparation d'une délibération reconstruit désormais les seuils à partir du snapshot du dossier source ; elle ne consulte pas la politique active du jour. Le moteur transmet aussi l'échelle configurée à l'objet de délibération.

La validation de la délibération vérifie l'identité du snapshot par rapport au dossier académique source. Le dépôt SQLite conserve ces champs et bloque leur modification après insertion. Le bulletin incorpore dans son propre snapshot l'échelle et le snapshot complet de politique, en plus de ses références de dossier/délibération ; le hash du bulletin couvre ainsi ces paramètres.

Le mode `COMPETENCY` est explicitement refusé pour la délibération et la validation du dossier tant que le registre de compétences n'est pas livré. Aucune décision automatique de promotion ou de certification officielle n'est introduite.

Validation ciblée complémentaire : **57 tests réussis** pour la préparation/validation des délibérations, leur persistance et les bulletins ; le parcours d'intégration échelle 100 → saisie → délibération → bulletin vérifie la continuité du même snapshot.

### 8.8. État de la base de développement après migrations

Avant les migrations 058–060, une copie de sauvegarde de `.local-data/edunova-dev.sqlite3` a été créée. Les migrations additives 058, 059 et 060 ont ensuite été appliquées explicitement à cette seule base. Le contrôle final `PRAGMA integrity_check` retourne `ok`, le dernier numéro est `060`, et le nombre de dossiers académiques/délibérations est resté à 0 avant et après migration. Aucun autre fichier de base n'a été utilisé pendant cette opération.

Le serveur local déjà lancé n'a pas été redémarré : le processus qui détient le port API n'avait pas été identifié de façon sûre dans la session précédente. Le code et la base de développement sont migrés, mais l'API actuellement exposée peut donc encore servir une ancienne version jusqu'à un redémarrage contrôlé depuis ce checkout.


### 8.9. Interface de configuration des politiques (15 décembre 2026)

La page « Mise en service » contient désormais une section « Évaluation et notation ». La direction peut créer un brouillon de politique, choisir son périmètre (établissement, année scolaire ou niveau d'une structure active), sélectionner le mode numérique/hybride/compétences, définir les seuils et l'échelle, saisir les niveaux de maîtrise et fixer les dates d'effet. L'activation et l'archivage sont des actions séparées ; l'interface empêche l'activation d'un brouillon lorsqu'une version est déjà active sur le même périmètre et indique qu'il faut archiver la version précédente. Les états de chargement, erreurs, réessai et confirmations sont gérés.

L'interface explique explicitement que les politiques par compétences sont enregistrables mais que leur registre, leur saisie et leur délibération ne sont pas encore disponibles. Le mode hybride exige désormais au moins deux niveaux de maîtrise côté domaine.

Validation frontend : **241 tests réussis sur 50 fichiers**, dont 7 tests ciblés de la page de configuration et de la mise en service ; `npx tsc -b`, Oxlint et build Vite réussis.

### 8.10. État du serveur local (limitation d'environnement)

Le port `8017` présente plusieurs sockets d'écoute concurrents (PID visibles `8332` et `10716`) dont les exécutables/commandes n'ont pas pu être identifiés de façon fiable. Les requêtes observées sur ce port répondent `404` pour `/academic-policies` et `/academic-structures`, alors que l'OpenAPI généré en mémoire depuis ce checkout contient bien ces routes. Un serveur de test démarré depuis ce checkout a été arrêté après constat de la collision ; seuls les processus lancés pendant cette vérification ont été arrêtés. Les processus inconnus n'ont pas été interrompus. Le frontend Vite déjà lancé pointe par défaut vers `8017` ; la nouvelle interface est dans le code, mais son intégration API en navigateur ne peut pas être certifiée tant que la collision de port n'est pas résolue.


### 8.11. Vérification d'intégration isolée et qualité (15 décembre 2026)

Pour éviter toute ambiguïté sur la base utilisée par les serveurs déjà présents, une copie de validation SQLite a été créée par l'API SQLite Backup à partir de `.local-data/edunova-dev.sqlite3` : `.local-data/runtime-validation.sqlite3`. Cette copie a été vérifiée (`integrity_check=ok`, migration `060`). Un backend isolé a été démarré sur `127.0.0.1:8028` avec cette copie et un secret JWT éphémère propre au processus. Son endpoint `/health` répond `200`; son OpenAPI expose 135 chemins, dont 4 routes de politiques et 8 routes de structures académiques. Cette instance est réservée à la validation, pas à la conservation des données de travail.

Une instance Vite isolée a été démarrée sur `127.0.0.1:5175` avec `VITE_API_URL=http://127.0.0.1:8028`. La page de connexion s'affiche (HTTP 200, titre EduNova, formulaire présent, aucune erreur JavaScript/console). La page d'inscription s'affiche aussi à 390 px de largeur, avec les cinq champs attendus et aucune erreur JavaScript/console. Aucune création de compte réelle n'a été effectuée dans ce test navigateur.

Validation ciblée consolidée : **189 tests backend réussis** (politiques, structures, dossiers académiques, notes, délibérations, bulletins, migrations ; 2 avertissements de dépréciation de dépendances), **241 tests frontend réussis sur 50 fichiers**, TypeScript réussi, Oxlint 0 erreur/0 avertissement, build Vite réussi (810 modules transformés).

Une tentative de suite backend complète a été interrompue volontairement après 8 % de progression car elle était beaucoup plus longue que la suite ciblée ; aucun résultat global de suite complète n'est revendiqué.

### 8.12. Exploitation locale et limites restantes

Le port historique `8017` reste en conflit (plusieurs PID écoutent dessus et ne sont pas identifiés de manière fiable). Un autre backend répond sur `8027` avec les routes récentes, mais sa base effective n'a pas pu être confirmée de façon indépendante ; il n'est donc pas déclaré comme instance de référence. La validation isolée est accessible sur `http://127.0.0.1:5175` avec API `http://127.0.0.1:8028`, toutes deux reliées à une copie de validation. L'instance habituelle `5173`/`8017` n'a pas été reconfigurée ni interrompue.

Aucun changement n'a été apporté aux bases historiques `edunova.db` ou `edunova_dev.db` pendant cette phase. L'incident antérieur de migration 058 sur `edunova.db` reste consigné dans la section dédiée.


### 8.11. Revalidation runtime et garde-fous de démarrage (15 décembre 2026)

Le conflit historique du port 8017 a été confirmé comme une occupation orpheline : Windows signale des sockets LISTENING associés à des PID qui ne correspondent à aucun processus visible via CIM/Task Manager. Aucun de ces PID inconnus n'a été interrompu. L'API a été démarrée sur `127.0.0.1:8027` et le frontend Vite sur `127.0.0.1:5174`, avec `VITE_API_URL=http://127.0.0.1:8027`. La vérification HTTP confirme : `/health` = 200, OpenAPI = 135 routes, 4 routes de politiques et 8 routes de structures, et les deux collections répondent 401 sans authentification. Le frontend répond 200 et son module API compilé pointe effectivement vers 8027.

Les scripts `start.ps1` et `start_backend.ps1` contrôlent désormais les ports avant le démarrage et échouent avec les PID occupés sans arrêter de processus. `.env.example` pointe vers `.local-data/edunova-dev.sqlite3` au lieu de `edunova.db`, afin de réduire le risque de lancer accidentellement l'application sur une base historique. Le guide local documente le changement de ports.

Validation backend ciblée : **195 tests réussis** couvrant politiques, structures, configuration académique, dossiers, délibérations, bulletins et migrations. Validation frontend complète : **241 tests réussis sur 50 fichiers**, TypeScript, Oxlint (0 avertissement/erreur) et build Vite réussis. Deux avertissements de dépréciation de dépendances FastAPI/Starlette sont connus et non bloquants. La suite backend complète (1 661 tests collectés) n'a pas été certifiée dans cette session ; son exécution globale s'est interrompue avant un rapport exploitable, donc seuls les 195 tests ciblés sont revendiqués.


### 8.13. Édition contrôlée des politiques en brouillon (15 décembre 2026)

Le cycle de configuration permet maintenant de modifier une politique au statut `DRAFT` sans créer une nouvelle version à chaque correction. Le périmètre (établissement/niveau/année) reste immuable après création ; un changement de périmètre exige une nouvelle politique. L'API `PATCH /academic-policies/{profile_id}` est réservée à `ADMIN`, vérifie le tenant, valide à nouveau les règles métier et effectue la modification dans une transaction `BEGIN IMMEDIATE` avec garde SQL `status = 'DRAFT'`. Les politiques actives ou archivées restent immuables ; une course entre édition et activation ne permet pas d'écraser une politique devenue active.

L'interface préremplit le formulaire depuis le brouillon, propose Modifier/Enregistrer/Annuler et conserve l'activation comme action séparée. Validation après ce lot : **190 tests backend ciblés réussis**, **242 tests frontend réussis sur 50 fichiers**, TypeScript, Oxlint (0 warning/0 erreur), Ruff et build Vite réussis.
