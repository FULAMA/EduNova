# EduNova — Proposition concrète d'accès élève

**Statut : tranche d’activation élève implémentée, à valider sur l’environnement de démonstration.**  
Décisions ratifiées : identifiant EduNova par élève, ADMIN seulement pour créer/révoquer, activation individuelle remise sous supervision de l’établissement.

## Implémenté dans cette tranche

- Migration additive `047` : identifiant de connexion distinct et invitations liées au tenant et à la fiche élève ; aucun changement de `edunova.db` n’a été effectué par les tests.
- Invitation aléatoire à usage unique, expiration de 24 h, condensat SHA-256 au repos, révocation et activation atomique du compte/membership/lien élève.
- Connexion par e-mail maintenue pour les comptes existants ; identifiant EduNova accepté. Les comptes élèves sans e-mail réel n’exposent pas l’alias technique.
- Création publique directe d’un compte élève refusée ; activation via invitation requise.
- Interface d’administration de la fiche élève pour créer/réémettre/annuler, afficher le lien une fois, et page publique de choix du mot de passe. Le lien doit être remis en personne.
- Tests ciblés unitaires et HTTP sur une base isolée : consommation unique, digest au repos, isolation tenant, rôle ADMIN, refus DIRECTION et connexion par identifiant.

Limites restantes : aucun envoi e-mail/SMS, aucun journal d’audit centralisé distinct de l’historique de l’invitation, aucune récupération de compte élève, et la réémission d’une invitation révoque l’invitation en attente précédente. Ces éléments doivent être traités avant déploiement de production.

## Faits confirmés dans le code

1. `/auth/register` crée un utilisateur avec rôle global `STUDENT`, mais le cas d'usage `RegisterUser` ne crée pas de membership tenant ni de `StudentUserLink`.
2. `POST /student-links` est réservé à `ADMIN`. Il accepte des IDs de compte et de fiche, et l'use case vérifie le compte actif, le membership actif et le rôle `STUDENT` dans le tenant. L'unicité est imposée aussi par la base : un compte élève et une fiche élève ne peuvent chacun avoir qu'un lien par tenant.
3. Le portail charge le dossier à partir du compte authentifié et du tenant actif. Aucun `student_id` n'est fourni par le navigateur pour choisir son dossier.
4. Le compte utilisateur exige actuellement une adresse e-mail globale unique. La fiche élève, elle, permet une adresse e-mail absente. Il n'existe pas de parcours général de création de membership ou d'invitation trouvé dans les routes inspectées.
5. Le parent a un compte séparé de rôle `PARENT`; la liaison à l'élève est N:M et le serveur protège l'accès aux seuls bulletins officiels selon la règle validée. Le code de liaison ne possède pas encore de commande de révocation.

## Flux cible recommandé — V1 élève

1. `ADMIN` retrouve ou crée la fiche élève. La détection D45 reste un avertissement humain ; aucune fusion ni liaison n'est déduite d'un nom ou d'une adresse.
2. L'établissement vérifie la personne et le canal de remise de l'accès, puis consigne qui a effectué la vérification et quand. Ne conserver une copie de document d'identité qu'après une décision de nécessité et de rétention.
3. `ADMIN` crée une invitation liée explicitement au `tenant_id` et au `student_id`. Le compte et le lien sont réservés dans un seul flux serveur ; aucune recherche automatique par e-mail ne relie un dossier existant.
4. L'élève reçoit un lien/code à usage unique via le canal approuvé et choisit son propre mot de passe. Aucun mot de passe temporaire partagé ou fourni par un employé.
5. L'activation consomme le secret une seule fois et crée, dans une transaction, `User` + `Membership(role=STUDENT)` + `StudentUserLink`. En cas d'échec, les trois écritures sont annulées.
6. Une invitation expire, peut être annulée avant utilisation et ne peut pas être réutilisée. Les tentatives sont limitées ; les erreurs publiques ne révèlent pas si une adresse ou une fiche élève existe.
7. Le serveur trace création, annulation et activation avec tenant, acteur, fiche liée, horodatage et résultat. Le secret brut ne va ni dans la base, ni dans les logs, ni dans l'audit.
8. Après activation, l'élève se connecte et arrive à son portail. Données de son dossier uniquement ; toute demande inter-tenant ou d'un autre élève reste refusée côté serveur.

## Découpage de livraison proposé

### Lot A — décision et contrat

Arrêter l'identité de connexion des élèves, les cas de mineurs, le canal de remise, l'autorité `ADMIN`/`DIRECTION`, les durées d'expiration et la récupération d'accès. Compléter les règles parentales séparément sans mélanger compte parent et compte élève.

### Lot B — domaine et persistance

Invitation persistée avec état `PENDING / CLAIMED / REVOKED / EXPIRED`, digest du secret, tenant, fiche élève, acteur, contact déclaré, dates. Migration uniquement après accord ; tests sur base isolée. Transaction atomique pour la création `User`, `Membership` et `StudentUserLink`.

### Lot C — API et sécurité

Commande staff d'invitation/annulation, commande publique d'activation au secret, limitation de tentatives, unicité et traitement des collisions d'adresse, contrôle tenant/RBAC, redaction des logs, audit métier et tests 401/403/404/409, rejeu, expiration et concurrence.

### Lot D — interface

Dans le détail élève : état de liaison du compte, inviter/révoquer avec confirmation, états « invitation en attente/activée/expirée », réémission contrôlée. Écran public d'activation sur mobile, mot de passe/confirmation, erreurs neutres et succès clair. Ajouter l'accès famille séparément quand la procédure de responsable est décidée.

### Lot E — recette

Sur base isolée : créer un élève, inviter, activer, se connecter, vérifier le bon dossier, vérifier qu'un autre élève et un autre tenant sont refusés, expirer/révoquer/réutiliser l'invitation, puis contrôler l'audit. Vérifier un appareil petit écran et le parcours clavier. Aucun test de ce lot n'est encore exécuté.

## Décisions qui empêchent de choisir le schéma

### A. Identifiant de connexion étudiant

- **A1 — E-mail personnel unique obligatoire.** Le plus simple avec `users.email UNIQUE`, mais exclut ou complique les élèves sans e-mail personnel et les frères/sœurs partageant une adresse.
- **A2 — Identifiant de compte EduNova par élève.** Permet un login sans e-mail personnel et évite de partager le compte du parent ; nécessite de définir création, format, collisions, récupération et changement d'identifiant.
- **A3 — Compte parent partagé avec l'élève.** À écarter : confond les rôles et étend les droits parent au dossier complet de l'élève.

**Recommandation : A2** pour un ERP accueillant des élèves mineurs ou sans e-mail. E-mail/téléphone reste un contact vérifié facultatif, pas l'identité de rattachement.

### B. Qui peut émettre une invitation élève ?

- **B1 — ADMIN seulement.** Suit l'API actuelle `POST /student-links` et réduit le nombre d'opérateurs.
- **B2 — ADMIN et DIRECTION.** Plus pratique à l'école ; exige de ratifier la nouvelle permission côté serveur et dans la matrice des rôles.

**Recommandation : B1** pour le premier pilote, B2 après revue des responsabilités et de l'audit.

### C. Remise de l'accès à un élève mineur

- **C1 — Activation par l'élève avec identifiant personnel EduNova, remise supervisée par l'établissement.** Recommandé ; parent n'obtient pas ses identifiants.
- **C2 — Activation par le responsable, mais compte final toujours `STUDENT`.** Risque que le responsable agisse comme l'élève ; définir assistance, consentement, changement de secret et distinction des sessions.
- **C3 — Aucun accès élève aux plus jeunes ; portail parent uniquement.** Nécessite une limite d'âge/niveau fixée par l'établissement et un comportement explicite du produit.

**Recommandation : C1** ; C2 peut être une procédure d'assistance ponctuelle, pas un partage d'identifiants. Les seuils d'âge et obligations juridiques restent à vérifier par l'établissement avant déploiement.

### D. Canal d'activation

Le dépôt ne montre pas de fournisseur de notification transactionnelle prêt à délivrer des invitations élèves dans ce flux. Recommandation pilote : remise supervisée d'un code à usage unique par le personnel, enregistré comme « remis en personne » sans prétendre qu'un SMS ou e-mail a été envoyé. L'envoi e-mail/SMS automatisé attend le contrat D24 complet (canal, destinataire vérifié, statut d'envoi, erreurs, secrets et audit).

## Critères de mise en service

- Aucune liaison fondée uniquement sur le nom ou la correspondance d'e-mail.
- Aucun compte actif lié à un autre tenant ou à une autre fiche que celle de l'invitation.
- Secret d'activation aléatoire, haché au repos, expirant, à usage unique et absent des logs.
- Activation transactionnelle atomique ; collision ou échec ne laisse aucun compte orphelin.
- Récupération et suspension documentées ; un compte désactivé ne peut plus obtenir de jeton.
- Procédure parent/enfant distincte, vérifiée et révocable avant son ouverture aux familles.
