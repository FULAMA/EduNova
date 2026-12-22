# Exploitation du worker Outbox

Le worker s’exécute comme un processus séparé de l’API. Il lit la même base persistante qu’EduNova, traite un lot borné, puis attend avant le lot suivant. Il intercepte les signaux d’arrêt et termine proprement.

## Démarrage local sous Windows

Depuis la racine du projet :

```powershell
./start_integration_worker.ps1
```

Le script utilise `.venv\Scripts\python.exe` et les réglages de base de données déjà configurés pour le projet. Si l’API utilise une variable d’environnement ou un fichier de configuration pour sa base, le worker doit recevoir exactement le même réglage. Il refuse une base en mémoire, qui ne serait pas partagée avec l’API.

## Supervision de déploiement

Le dépôt ne crée pas de service Windows ou Linux sur la machine. En production, configurez le gestionnaire de processus du déploiement afin de :

- démarrer le worker au démarrage du serveur, après disponibilité de la base ;
- le relancer en cas de sortie inattendue avec un délai progressif ;
- empêcher plusieurs instances locales de traiter le même fichier SQLite simultanément ;
- transmettre les journaux standard et d’erreur à la collecte habituelle ;
- arrêter le processus avec `SIGTERM`/`SIGINT` avant l’arrêt de la base.

Exemple de paramètres Task Scheduler Windows : démarrage du système, exécuter sous le compte de service EduNova, programme `powershell.exe`, arguments `-NoProfile -ExecutionPolicy Bypass -File E:\EduNova\start_integration_worker.ps1`, relancer après échec, et ne pas démarrer une deuxième instance si la tâche tourne déjà.

Exemple de service `systemd` à adapter au chemin et au compte du déploiement :

```ini
[Unit]
Description=EduNova Integration Outbox Worker
After=network.target

[Service]
Type=simple
User=edunova
WorkingDirectory=/srv/edunova
EnvironmentFile=/etc/edunova/worker.env
ExecStart=/srv/edunova/.venv/bin/python -m src.infrastructure.events.worker
Restart=on-failure
RestartSec=5s
TimeoutStopSec=30s
KillSignal=SIGTERM

[Install]
WantedBy=multi-user.target
```

## Lecture des états

`DELIVERED` indique qu’un consommateur déclaré a terminé son traitement. `NO_CONSUMER` indique que le contrat est connu, mais qu’aucun consommateur métier n’est configuré. `UNKNOWN_TYPE` indique un type non reconnu. `RETRY` et `DEAD` décrivent des échecs de traitement. Les événements académiques restent en `NO_CONSUMER` tant qu’aucun consommateur réel et autorisé n’est défini; le worker ne leur attribue pas un succès fictif.

Le worker actuel journalise démarrage, arrêt et lots tentés. Des métriques, alertes d’ancienneté/volume et un écran de relance autorisée pour `DEAD` restent à fournir pour une exploitation complète.
