# Lot 2 — Pointage collectif et accès du bureau

Date : 15/12/2026  
Branche : \`dev/edunova-completion-2026-12-14\`  
Périmètre : parcours de pointage collectif, autorisations du bureau de direction et traçabilité.

## 1. Décision métier

Le pointage ne doit pas dépendre exclusivement de l'enseignant. Le bureau de direction doit pouvoir ouvrir une classe, consulter son roster et enregistrer les présences.

Dans le modèle de rôles actuel, le rôle \`DIRECTION\` représente cette responsabilité de bureau. Le rôle \`ADMIN\` conserve également cet accès. Aucun nouveau rôle générique « secrétaire » n'a été ajouté : le modèle ne définit pas encore les responsabilités, le périmètre et le processus d'attribution d'un tel rôle.

Les enseignants affectés à une classe conservent l'accès API de pointage collectif, avec vérification de leur affectation active. La page de gestion est actuellement exposée dans l'application au bureau (\`ADMIN\` et \`DIRECTION\`).

## 2. Parcours utilisateur

1. Le membre du bureau ouvre **Présences**.
2. Il choisit la classe, l'année scolaire, la période et la date.
3. Il charge le roster actif de la classe.
4. Les élèves déjà pointés apparaissent comme enregistrés et ne sont pas resoumis.
5. Pour les élèves non encore pointés, il choisit \`PRESENT\`, \`ABSENT\` ou \`LATE\`.
6. Une action explicite permet de marquer les élèves encore non pointés comme présents; les absences et retards peuvent être marqués comme justifiés.
7. L'application envoie une seule commande collective.
8. Le roster est rechargé depuis le serveur après enregistrement.

Le formulaire individuel et les statistiques historiques restent disponibles dans la page existante.

## 3. Contrat API et sécurité

- \`GET /attendance/roster\` : ADMIN, DIRECTION ou enseignant affecté.
- \`POST /attendance/bulk\` : ADMIN, DIRECTION ou enseignant affecté.
- Les rôles sont lus depuis le membership actif du tenant via \`get_active_membership_role\`, pas depuis le rôle global du compte.
- Un parent, un élève ou un autre rôle non autorisé est refusé.
- Un enseignant doit posséder une affectation active sur la classe et l'année concernées. Les alias de rôle \`PROF\` et \`TEACHER\` sont reconnus.
- Les opérations individuelles, statistiques, consultation d'historique et correction autorisent ADMIN et DIRECTION.
- Les corrections conservent le contrôle de version optimiste (\`expected_version\`) et l'historique des changements.

## 4. Intégrité des données

- Le roster provient des affectations opérationnelles actives de \`student_assignments\`, et non de la seule liste administrative des élèves.
- Les élèves sans affectation active dans la classe/année ne peuvent pas être pointés.
- Les identifiants d'élèves dupliqués dans un même payload sont refusés.
- \`record_many\` utilise une transaction SQLite \`BEGIN IMMEDIATE\`.
- Si un relevé existe déjà pour un élève à cette date, l'opération collective échoue en HTTP 409 et aucun nouvel enregistrement du lot n'est conservé.
- Chaque relevé porte \`recorded_by\`; l'historique conserve également l'auteur, la date et la version.
- Le pointage existant n'est pas écrasé silencieusement. Les corrections passent par l'endpoint versionné dédié.

## 5. Changements réalisés

Backend :
- accès DIRECTION sur les routes de consultation et de correction de présence;
- accès DIRECTION en lecture des périodes académiques;
- rôle de membership actif utilisé pour les routes roster et bulk;
- support des rôles enseignants canoniques et historiques;
- tests de refus d'un rôle global plus privilégié que le membership actif;
- tests de rollback d'un lot confronté à un relevé déjà existant.

Frontend :
- accès Présences dans la matrice RBAC et la navigation DIRECTION;
- chargement du roster par classe/date/période;
- statuts et justification pour les élèves non encore pointés;
- présences déjà enregistrées affichées en lecture seule dans le lot;
- action « Marquer les non-pointés présents »;
- envoi groupé unique, blocage des soumissions invalides et rechargement après conflit;
- styles de tableau adaptés aux petits écrans.

## 6. Validation

Backend ciblé :
- 63 tests réussis sur les modules présence, sécurité du pointage collectif, cycle de vie étudiant et affectations;
- Ruff : aucune erreur sur les fichiers Python contrôlés;
- Mypy : aucune erreur sur les deux modules applicatifs/API contrôlés.

Frontend :
- 236 tests réussis sur 49 fichiers lors de la suite complète;
- 24 tests ciblés réussis après le dernier ajustement du pointage;
- Oxlint : 0 avertissement, 0 erreur;
- TypeScript : réussi;
- build Vite : réussi, 804 modules transformés, bundle initial 334.99 kB (105.77 kB gzip).

Deux avertissements backend non bloquants restent visibles dans les tests : dépréciation de l'API OpenTelemetry et dépréciation de l'intégration httpx/Starlette du TestClient.

## 7. Limites et prochaines étapes

- La page de pointage est actuellement accessible à ADMIN et DIRECTION. Une interface dédiée au professeur pourra être ouverte après vérification de son périmètre de classes et des endpoints de sélection des classes affectées.
- Le rôle « secrétaire » n'existe pas encore dans le catalogue de membership. Il ne faut pas accorder les droits du bureau à ACCOUNTANT ou CASHIER par simple approximation.
- La correction de présence est versionnée, mais le motif obligatoire et la justification documentaire d'une correction restent à spécifier.
- Le suivi parent/élève des absences et notifications sera traité après stabilisation de ce flux.
- Le fonctionnement hors ligne et la synchronisation différée ne font pas partie de cette tranche.

Aucune migration n'a été créée ou appliquée. Aucune base historique n'a été modifiée. Aucun commit, push ou déploiement n'a été effectué.
