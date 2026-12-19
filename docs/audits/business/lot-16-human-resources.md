# Lot 16 — Gestion des ressources humaines et invitations sécurisées

Date : 15 décembre 2026  
Branche : `dev/edunova-completion-2026-12-14`  
Migration : `065_staff_hr`

## Fonctionnalités livrées

- Dossier professionnel par compte et par établissement : prénom, nom, téléphone professionnel, matricule interne, fonction, département, date d'embauche et statut d'emploi.
- Répertoire RH avec recherche, filtres de statut et pagination.
- Contrats : type, référence, dates, statut et notes internes.
- Affectations professionnelles : historique d'affectation rattaché au dossier RH.
- Congés et absences : demandes individuelles, file de validation, décision motivée et consultation par le demandeur.
- Espace « Mes congés » pour les membres du personnel.
- Invitations de personnel limitées aux rôles canoniques ADMIN, DIRECTION, PROF, ACCOUNTANT et CASHIER.

## Sécurité des invitations

- Jeton aléatoire généré côté serveur avec 32 octets d'entropie.
- Seul le hash SHA-256 du jeton est stocké en base.
- Expiration configurable entre 1 et 168 heures.
- Une seule invitation en attente par adresse et par établissement.
- Acceptation par un compte déjà authentifié ; l'adresse du compte doit correspondre exactement à l'adresse invitée.
- Création de l'adhésion et acceptation de l'invitation dans une transaction.
- Rejeu, révocation, expiration et rattachement existant refusés.
- ADMIN peut inviter les rôles autorisés ; DIRECTION ne peut inviter que PROF.
- Le jeton brut n'est retourné qu'à la création, jamais dans la liste des invitations.

## API principale

- `GET /hr/staff`
- `PUT /hr/staff/{user_id}/profile`
- `POST/GET /hr/staff/{profile_id}/contracts`
- `POST/GET /hr/staff/{profile_id}/assignments`
- `POST /hr/staff/{profile_id}/leave-requests`
- `GET /hr/leave-requests`
- `POST /hr/leave-requests/{leave_id}/decision`
- `POST /hr/invitations`
- `GET /hr/invitations`
- `POST /hr/invitations/{invitation_id}/revoke`
- `POST /hr/invitations/accept`
- Routes personnelles `/hr/me/profile` et `/hr/me/leave-requests`.

## Limites connues

- La livraison d'invitation est encore manuelle : l'API retourne un lien/jeton à transmettre de manière sécurisée. Aucun e-mail ou SMS n'est prétendu envoyé.
- Les contrats sont des enregistrements structurés ; les fichiers contractuels signés ne sont pas encore gérés.
- La paie, les rémunérations, les avantages, les retenues, les bulletins de paie, les évaluations de performance et le dossier disciplinaire ne sont pas implémentés.
- Les justificatifs médicaux ne doivent pas être stockés dans les champs libres de congé.
- Une politique de conservation et d'accès aux dossiers RH doit être validée avant production.

## Validation

- Tests RH inclus dans la suite backend ciblée.
- Les tests couvrent le cloisonnement tenant, la création de profil, les contrats/affectations, les congés et les règles d'invitation.
- Aucun fournisseur d'e-mail externe n'est appelé pendant les tests.
- Migration appliquée uniquement aux bases de test en mémoire et à la copie locale de validation.

## Durcissement complémentaire — 16 décembre 2026

- Les statuts RH, types/statuts de contrats, types/statuts d'affectation, types de congé et décisions sont validés par des littéraux Pydantic avant l'accès SQL ; une valeur métier inconnue ne peut plus provoquer une erreur SQLite 500.
- Les e-mails d'invitation sont normalisés en minuscules et vérifiés avec un format minimal avant la génération du jeton.
- Une invitation est refusée si l'adresse possède déjà un rattachement à l'établissement ; une invitation expirée passe à `EXPIRED` et produit un événement d'audit.
- Le formulaire RH recharge les informations du membre sélectionné, permet de saisir la date d'embauche et affiche l'historique des contrats et affectations.
- Les invitations restent limitées à un compte déjà authentifié correspondant exactement à l'adresse invitée ; le parcours d'inscription initial du compte invité et l'envoi e-mail automatisé restent des étapes distinctes à finaliser.
- Validation additionnelle : 42 tests ciblés sur les lots administratifs 16 à 20, 31 tests sur le flux de notes et politiques académiques, build TypeScript/Vite et Oxlint sans avertissement.

