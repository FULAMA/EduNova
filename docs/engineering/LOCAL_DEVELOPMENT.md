# Développement local sécurisé

## Démarrage

Depuis n'importe quel répertoire, lancer le script start.ps1 à la racine du dépôt. Le script résout sa racine avec PSScriptRoot et démarre l'API sur 127.0.0.1:8017 ainsi que Vite sur 127.0.0.1:5173.

Le démarrage :
- utilise .local-data/edunova-dev.sqlite3 dans le worktree courant si EDUNOVA_DATABASE_PATH n'est pas défini ;
- génère un secret JWT aléatoire pour la session si aucun secret valide n'est fourni ;
- désactive le seed de démonstration par défaut ;
- ne lie pas le backend à une interface réseau externe par défaut ;
- ne crée pas de compte administrateur de démonstration avec des identifiants connus.

Les scripts historiques start.cmd, start_edunova.bat et run_backend.ps1 délèguent désormais aux scripts sécurisés.

## Seed local explicite

Le seed n'est utile que pour un environnement local jetable. Avant de lancer le backend, définir explicitement :

- EDUNOVA_DEV_SEED=true
- EDUNOVA_DEV_SEED_EMAIL avec une adresse locale dédiée
- EDUNOVA_DEV_SEED_PASSWORD avec un mot de passe d'au moins 16 caractères

Ne jamais réutiliser ces identifiants en staging ou production. Le script refuse le seed si l'hôte n'est pas loopback.

## Paramètres facultatifs

- EDUNOVA_BIND_HOST : 127.0.0.1 par défaut.
- EDUNOVA_PORT : 8017 par défaut.
- EDUNOVA_FRONTEND_PORT : 5173 par défaut.
- EDUNOVA_DATABASE_PATH : chemin de la base de développement ; par défaut, `.local-data/edunova-dev.sqlite3` dans le worktree.
- EDUNOVA_DATABASE_URL : URL PostgreSQL optionnelle en développement, obligatoire en staging/production. Sur Windows, `start_postgresql.ps1` démarre un cluster local isolé et passe l'URL à EduNova sans afficher le mot de passe.
- EDUNOVA_JWT_SECRET : secret de 32 caractères minimum ; sinon un secret éphémère est généré.
- EDUNOVA_ALLOW_NETWORK_BINDING=true : opt-in explicite pour écouter sur une interface réseau. À utiliser seulement après configuration du pare-feu, du CORS, des secrets, de l'authentification et du TLS.

## Vérification

Exécuter verify_edunova.ps1 depuis n'importe quel répertoire. Ce script vérifie uniquement la présence des composants et les endpoints HTTP/CORS. Il ne crée pas de compte, n'envoie pas de message et ne modifie pas de données métier.

Pour les tests, utiliser une base en mémoire ou un répertoire temporaire. Ne jamais utiliser edunova.db ou edunova_dev.db persistantes du poste comme base de test automatisée.

## Conflit de port

Les scripts vérifient maintenant les ports API et Vite avant de lancer les services. Si un port est déjà occupé, ils affichent les PID détectés et s'arrêtent sans interrompre de processus. Pour utiliser d'autres ports :

```powershell
$env:EDUNOVA_PORT = "8027"
$env:EDUNOVA_FRONTEND_PORT = "5174"
.\start.ps1
```

Le script frontend transmet automatiquement `VITE_API_URL` vers le port API choisi. Ne terminez jamais un PID inconnu pour libérer un port ; identifiez d'abord son processus et son rôle.
