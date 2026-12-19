# Lot 26 — Sécurisation de la délibération et séparation période / promotion annuelle

Date : 17 décembre 2026  
Migration : `081_deliberation_scope`

## 1. Portée explicite

Les délibérations portent désormais un champ `scope` :
- `PERIOD` : décision de suivi pour une période ;
- `SEMESTER` : décision semestrielle ;
- `ANNUAL` : décision annuelle de promotion.

Les anciennes lignes reçoivent `PERIOD` par défaut. La portée est conservée par le repository, l'API et le snapshot du bulletin. L'idempotence refuse de réutiliser la même version du dossier avec une portée ou une politique différente.

Le moteur actuel de préparation génère uniquement des délibérations `PERIOD`. Les moteurs SEMESTER et ANNUAL nécessitent encore l'agrégation des quatre périodes et les règles versionnées du profil scolaire.

## 2. Corrections de sûreté

- Une moyenne supérieure au seuil ne peut plus neutraliser un nombre de matières échouées supérieur au maximum autorisé : la décision devient FAILED.
- Un dossier validé vide (aucun résultat de matière et moyenne nulle) ne peut plus générer une délibération.
- La promotion annuelle refuse désormais les décisions PERIOD et SEMESTER, même si elles sont VALIDATED et ADMITTED.
- La promotion attend donc une délibération ANNUAL, qui n'est pas encore générable. Cette restriction est intentionnelle : aucun passage de classe ne doit être déclenché sur une simple période de contrôle.
- La version du dossier est toujours vérifiée avant toute décision de promotion.

## 3. API et frontend

Le endpoint qui préparait la délibération était auparavant un GET avec effet de bord. Il est séparé en deux opérations :
- `GET /academic-records/{student_id}/{period_id}/deliberation` : lecture seule, retourne 404 si aucune délibération n'existe pour la version validée ;
- `POST /academic-records/{student_id}/{period_id}/deliberation` : prépare de manière idempotente la délibération de période.

Le portail administratif appelle POST après validation du dossier ; le flux de promotion lit la délibération existante avec GET. Les rôles ADMIN et DIRECTION sont acceptés pour préparer et consulter. Le frontend masque également l'action de passage si la portée n'est pas ANNUAL et explique pourquoi une décision de période ne suffit pas.

## 4. Bulletin

Le snapshot de bulletin inclut désormais la portée de la délibération. Le renderer PDF n'a pas été modifié dans ce lot : la recherche de contexte n'a pas retrouvé l'image originale du bulletin fourni, seulement une description partielle. La fidélité visuelle exacte ne doit pas être simulée. Avant de modifier la mise en page, il faudra réexaminer le PNG/JPG ou le PDF source.

Le modèle cible déjà retenu comprend 2 semestres et 4 périodes, avec les branches, travaux journaliers, examens, maxima, totaux, repêchage, synthèse, pourcentage, rang, application, conduite, décision, signatures et cachet. Les champs et formules ne seront pas fabriqués en l'absence de données et de règles versionnées.

## 5. Vérifications

- Tests du moteur de décision, des cas d'usage, du repository, de l'idempotence, des conflits de portée, des transitions, de la promotion et des routes HTTP.
- Tests frontend du service étudiant, de la fiche élève et du flux d'inscription/promotion.
- La portée est conservée dans le snapshot du bulletin.
- Le rendu PDF reste inchangé.

Une importation de l'application ASGI pendant la collecte des tests a créé l'instance globale `app` alors que `EDUNOVA_DATABASE_PATH` pointait vers `edunova.db`. Les métadonnées de cette base ont changé pendant cette fenêtre ; l'instance a pu initialiser le schéma et appliquer des migrations. Son contenu interne n'a pas été inspecté : la base doit être considérée comme potentiellement migrée et non vérifiée. Aucun rollback, restauration ou nouvelle ouverture n'a été tenté. Le `tests/conftest.py` force désormais `EDUNOVA_DATABASE_PATH=:memory:` avant tout import de l'application ; un test de vérification post-correction n'a pas modifié les métadonnées de la base. Aucun commit, push ou déploiement n'a été effectué.


## 6. Bulletin RDC — renderer PDF version 3

La référence visuelle fournie par l'utilisateur a été retrouvée dans la bibliothèque et utilisée pour réaligner le renderer :
- page A4 portrait ;
- drapeau national dessiné en vectoriel et en-tête institutionnel RDC / ministère ;
- identifiant en cases, province éducationnelle et identité école/élève en deux colonnes ;
- titre de bulletin avec classe, humanités, option et année scolaire ;
- tableau à deux niveaux avec Premier semestre, Second semestre, T.G. et Examen de repêchage ;
- maxima, quatre périodes, examens, totaux, place/effectif, application, conduite, décision et zones de signatures/cachet ;
- empreinte et version du bulletin conservées en pied de page.

Le renderer utilise maintenant le modèle de grille même pour les dossiers historiques. Lorsque les quatre périodes et les examens ne sont pas disponibles, les cellules restent vides et une note l'indique ; les anciennes moyennes consolidées sont affichées comme telles, sans les transformer en notes de période.

Limites qui restent explicites :
- l'emblème circulaire officiel est un emplacement réservé, pas un faux logo ;
- les snapshots actuels ne contiennent pas encore tous les détails d'identité de l'établissement et de l'élève ;
- l'agrégation annuelle depuis les quatre périodes, les maxima configurables par branche et les notes d'examen doivent être reliés à une politique scolaire versionnée avant qu'un bulletin annuel soit considéré comme complet.

Validation finale de ce lot après réalignement du PDF : 68 tests backend ciblés réussis, Ruff et compilation Python réussis, `git diff --check` réussi. La suite a été exécutée dans un répertoire temporaire distinct afin d'éviter le verrouillage Windows du répertoire de tests partagé.
