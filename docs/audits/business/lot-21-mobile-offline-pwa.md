# Lot 21 — Mode mobile et hors ligne (PWA)

Date : 15 décembre 2026  
Périmètre : PWA responsive et pointage des présences.

## Fonctionnalités livrées

- Shell PWA et ressources statiques mises en cache par le service worker.
- Les réponses API et données métier ne sont jamais mises en cache par le service worker.
- Dernière identité validée conservée dans la session de navigateur afin de permettre l'ouverture en mode déconnecté pendant cette session ; la session est revalidée au retour du réseau.
- Métadonnées de pointage et roster récemment consultés conservés dans IndexedDB sous chiffrement AES-GCM.
- Clé CryptoKey non exportable conservée dans IndexedDB, isolée par utilisateur.
- Pointages individuels et par classe pouvant être mis en attente hors ligne.
- Corrections de pointage et opérations sensibles restent bloquées sans connexion.
- Synchronisation au retour du réseau via l'événement online ; Background Sync sert de signal lorsque le navigateur le supporte et que l'application dispose d'un client actif.
- Si le serveur répond 409 après une tentative potentiellement déjà enregistrée, le client relit le roster et compare les statuts ; lot identique supprimé de la file, écart marqué CONFLICT pour revue humaine.
- La déconnexion volontaire efface les données locales chiffrées de l'appareil.

## Garanties et limites

- Le service worker ne détient pas de jeton d'authentification et ne synchronise pas des données sensibles en arrière-plan lorsque l'application est fermée.
- La synchronisation se produit lorsque l'application est ouverte et que la connexion revient.
- Les conflits ne sont jamais écrasés automatiquement.
- Le hors ligne métier est limité au pointage des présences ; finances, RH, secrétariat, notes, délibérations et portails nécessitent encore le réseau.
- L'interface est une PWA mobile responsive ; l'application Flutter native et sa base locale synchronisée ne sont pas encore livrées.
- Le cache hors ligne dépend du dernier chargement du roster sur l'appareil ; une classe dont le roster n'a jamais été chargé nécessite une connexion initiale.

## Validation

- Build TypeScript/Vite réussi.
- Tests frontend existants de présence et d'authentification, plus test de session hors ligne.
- Syntaxe du service worker validée par Node.
- Aucun stockage de données personnelles en clair dans le cache IndexedDB applicatif.

