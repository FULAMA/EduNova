# Configurer la connexion Google — EduNova

## Architecture utilisée

EduNova utilise Google Identity Services (GIS) avec le flux One Tap / bouton Google et un ID token OpenID Connect transmis à l'API. L'API vérifie la signature, l'émetteur, l'audience (client ID), l'expiration et le nonce avant de rechercher une identité Google déjà liée à un compte EduNova.

Aucun client secret Google n'est nécessaire pour ce flux de connexion par ID token. Ne jamais ajouter de secret OAuth dans le frontend ou dans Git.

## 1. Créer le client OAuth Google

1. Ouvrir https://console.cloud.google.com/
2. Sélectionner ou créer le projet Google Cloud d'EduNova.
3. Configurer l'écran de consentement OAuth (nom de l'application, e-mail de support et coordonnées développeur).
4. Pendant les tests, laisser le type d'audience approprié et ajouter les comptes Google de test comme utilisateurs de test si l'application est en mode Test.
5. Créer un identifiant OAuth de type **Application Web**.
6. Dans **Origines JavaScript autorisées**, ajouter les origines réellement utilisées :
   - `http://127.0.0.1:5178` (prévisualisation locale actuelle)
   - `http://localhost:5178` seulement si l'application est aussi ouverte avec localhost
   - le domaine HTTPS de production lorsqu'il sera disponible.
7. Pour le flux GIS par popup utilisé par EduNova, les URI de redirection ne sont normalement pas nécessaires. Ne pas ajouter d'URI fictive.
8. Copier le **Client ID** (format se terminant généralement par `.apps.googleusercontent.com`).

## 2. Configurer les deux applications

Le même Client ID public doit être défini côté navigateur et côté API.

Frontend : créer `frontend/.env.local` à partir de `frontend/.env.example` puis renseigner :

```dotenv
VITE_API_URL=http://127.0.0.1:8031
VITE_GOOGLE_CLIENT_ID=VOTRE_CLIENT_ID.apps.googleusercontent.com
```

Backend : définir `EDUNOVA_GOOGLE_CLIENT_ID` dans l'environnement du processus API, avec exactement la même valeur.

Ne pas inscrire de valeur réelle dans les fichiers `.env.example`, les sources, les captures d'écran ou Git. Redémarrer Vite et l'API après modification des variables.

## 3. Conditions d'accès EduNova

- L'identité Google doit déjà être liée à un compte EduNova existant.
- La liaison est une opération distincte, réalisée depuis une session EduNova authentifiée avec réauthentification.
- Une adresse e-mail Google vérifiée ne crée pas automatiquement un compte et ne confère aucun rôle.
- L'établissement est déterminé par le code fourni ou par l'unique appartenance active. Si le compte appartient à plusieurs établissements, son identifiant d'établissement est requis.
- Les appartenances et l'état actif de l'établissement sont contrôlés côté serveur.
- La 2FA EduNova reste applicable après la vérification Google.

## 4. Vérifications avant mise en production

- Client ID identique côté frontend et backend.
- Origines JavaScript autorisées strictement limitées aux domaines réellement utilisés.
- HTTPS obligatoire en production.
- Tester jeton expiré, audience incorrecte, nonce invalide ou rejoué, e-mail non vérifié, compte désactivé, identité non liée et utilisateur sans appartenance active.
- Tester un compte membre d'un seul établissement et un compte membre de plusieurs établissements.
- Vérifier que l'identifiant Google `sub` est utilisé pour lier l'identité, jamais l'e-mail seul.
- Vérifier que les journaux ne contiennent ni ID token, ni nonce brut, ni secret.

## État actuel

L'intégration applicative GIS et la vérification serveur sont présentes. La résolution de l'établissement a été adaptée pour les comptes à appartenance unique. Les tests automatisés ciblés passent.

L'environnement local de développement est maintenant configuré avec le Client ID OAuth public EduNova dans `frontend/.env.local` et dans l'environnement du processus API (`EDUNOVA_GOOGLE_CLIENT_ID`). Les variables backend et CORS sont également persistées dans l'environnement utilisateur Windows. Les fichiers locaux sont ignorés par Git.

Les services répondent sur `http://127.0.0.1:5178` (frontend) et `http://127.0.0.1:8031` (API). L'injection du Client ID dans le module Vite, le chargement par les paramètres backend, l'endpoint nonce et l'en-tête CORS ont été vérifiés. Les tests automatisés Google et frontend passent. Une authentification Google interactive réelle reste à confirmer dans le navigateur avec un compte dont l'identité Google est déjà liée à un compte EduNova actif. Le script GIS distant a renvoyé HTTP 403 lors d'un contrôle réseau PowerShell ; il faut donc confirmer son chargement depuis le navigateur utilisateur avant de déclarer le parcours OAuth de bout en bout validé.
