# Lot 10 — Documents administratifs et chronologie du dossier

Date : 15 décembre 2026  
Branche : `dev/edunova-completion-2026-12-14`

## Objectif

Permettre à l'administration de conserver les pièces justificatives du dossier élève, d'en contrôler les métadonnées et de tracer les opérations sans exposer les fichiers aux rôles financiers, pédagogiques ou aux portails parent/élève.

## Fonctionnalités livrées

- Ajout, consultation, téléchargement et archivage des documents depuis la fiche administrative de l'élève.
- Catégories : acte de naissance, pièce d'identité, photo, certificat médical, bulletin antérieur, certificat de transfert, fiche d'inscription, autorisation parentale et autre.
- Métadonnées : intitulé, nom du fichier, type MIME, taille, empreinte SHA-256, dates d'émission et d'expiration, description.
- Formats acceptés : PDF, JPEG et PNG ; vérification de la signature binaire et du type MIME déclaré.
- Limite par fichier : 5 Mo ; limite par dossier : 100 pièces et 50 Mo cumulés.
- Archivage logique : le document reste conservé et visible dans l'historique ; il ne peut plus être téléchargé depuis l'API courante.
- Journal append-only : ajout, téléchargement, archivage, acteur et horodatage.
- Chronologie consolidée : événements de cycle de vie de l'élève, responsables légaux et documents.

## Sécurité

- Chiffrement authentifié AES-256-GCM du contenu binaire avant stockage SQLite.
- Nonce aléatoire de 96 bits par fichier ; identifiants du tenant, de l'élève, du document et version de clé liés en données authentifiées.
- Empreinte SHA-256 vérifiée après déchiffrement.
- Aucun stockage en clair de la pièce jointe ; si la clé est absente ou invalide, l'upload échoue avec HTTP 503.
- Autorisations API exclusivement ADMIN et DIRECTION.
- Cloisonnement tenant + élève sur les opérations de lecture, téléchargement et archivage.
- En-têtes de téléchargement `private, no-store` et `X-Content-Type-Options: nosniff`.
- Triggers SQLite empêchant la modification ou suppression des événements d'audit.

### Configuration obligatoire de la clé

La variable `EDUNOVA_DOCUMENT_ENCRYPTION_KEY` doit contenir une clé aléatoire de 32 octets encodée en Base64 URL-safe. Les scripts locaux actuels ne chargent pas automatiquement un fichier `.env` : la clé doit être fournie à l'environnement du processus.

Exemple PowerShell Windows (à exécuter une seule fois pour créer une clé persistante au niveau du compte utilisateur, puis redémarrer les terminaux) :

```powershell
$bytes = [byte[]]::new(32)
[Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
$key = [Convert]::ToBase64String($bytes)
[Environment]::SetEnvironmentVariable("EDUNOVA_DOCUMENT_ENCRYPTION_KEY", $key, "User")
$env:EDUNOVA_DOCUMENT_ENCRYPTION_KEY = $key
Remove-Variable key, bytes
```

Ne jamais placer cette clé dans Git, dans la base de données ou dans le même jeu de sauvegarde que SQLite. Sauvegarder la clé séparément dans un gestionnaire de secrets sécurisé. La perte de la clé rend les fichiers chiffrés irrécupérables. La version de chiffrement enregistrée est `v1` ; une procédure de rotation de clé n'est pas encore livrée. Ne pas remplacer la clé après avoir stocké des documents.

## API

Sous `/students/{student_id}/documents` :
- `GET` : métadonnées des documents, actifs et archivés.
- `POST` : dépôt JSON Base64, validé et chiffré.
- `GET /{document_id}/download` : téléchargement après autorisation et déchiffrement.
- `POST /{document_id}/archive` : archivage logique.
- `GET /timeline` : chronologie consolidée du dossier.

## Limites explicites avant production

- Le contenu est stocké dans SQLite : adapté à ce lot de fondation et aux pièces de petite taille, mais pas à une volumétrie importante. Un stockage objet privé avec URLs signées, quotas tenant et sauvegarde dédiée sera nécessaire à l'échelle.
- Aucun antivirus ou moteur de désarmement de fichiers n'est encore branché. La signature binaire ne prouve pas qu'un fichier est sain.
- La clé v1 n'a pas de mécanisme de rotation automatique ; il faudra un workflow de re-chiffrement avant toute rotation.
- La chronologie couvre les statuts du cycle de vie élève, les relations responsables et les opérations documentaires. Les modifications des données d'identité, les transitions détaillées d'inscription et les opérations du secrétariat doivent encore être ajoutées pour prétendre à une chronologie exhaustive.
- La politique de conservation légale, les délais d'archivage et les règles de suppression à échéance restent à définir avec l'établissement et les obligations applicables en RDC.
- Les pièces médicales et les informations sensibles ne doivent pas être chargées en production avant validation de la politique de confidentialité, de conservation, de sauvegarde et des accès.

## Validation exécutée

- Backend ciblé : 50 tests réussis sur les suites HTTP des élèves et des documents, avec bases en mémoire.
- Frontend : 252 tests réussis sur 51 fichiers.
- Oxlint : 0 warning, 0 error.
- Build TypeScript/Vite : réussi, 816 modules transformés.
- Migration additive `062` ; aucune base persistante métier ou de développement n'a été migrée.
- Aucun commit, push ou déploiement.
