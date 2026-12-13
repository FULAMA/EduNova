# EduNova — Conception hors ligne et synchronisation V1

**Statut :** proposition d'architecture. Aucune capacité hors ligne nouvelle n'est déclarée livrée.

## 1. Objectif
Permettre certaines tâches malgré une connexion intermittente sans doublons, perte silencieuse ni exposition de données scolaires sur appareil partagé. Le mode hors ligne ne signifie pas que toutes les opérations sont possibles sans réseau.

## 2. Niveaux de capacité

| Niveau | Capacité | Risque / décision |
|---|---|---|
| L0 | Message réseau clair et reprise manuelle | Base |
| L1 | Cache lecture limité, fraîcheur affichée | Pilote limité |
| L2 | Brouillons locaux non soumis, synchro explicite | Après chiffrement et tests |
| L3 | File d'opérations idempotentes et résolution de conflits | Après validation sécurité |
| L4 | Finance, publication et délibération hors ligne | Exclu du premier pilote |

## 3. Périmètre pilote recommandé
Commencer par cache restreint du roster affecté et brouillon local d'appel non publié. Afficher les états local, en attente, synchronisé, conflit et erreur. Action explicite de synchronisation. Ne pas mettre en cache par défaut les données financières, bulletins complets ou données personnelles non nécessaires.

## 4. Métadonnées d'opération locale
Chaque opération contient un identifiant aléatoire, tenant et acteur déclarés à revalider côté serveur, type de ressource et d'opération, version de payload, version de base, horodatage client informatif, clé d'idempotence et état local.

Le serveur ne fait pas confiance à l'horloge ni au tenant du client. Il réauthentifie l'acteur et recalcule les invariants.

## 5. Synchronisation
1. Réauthentifier l'utilisateur.
2. Vérifier tenant et adhésion.
3. Vérifier permissions et affectations actuelles.
4. Envoyer opération avec clé d'idempotence et version de base.
5. Valider schéma et invariants.
6. Détecter répétition, conflit ou révocation.
7. Enregistrer atomiquement.
8. Retourner un résultat par opération.
9. Marquer synchronisé seulement après confirmation serveur.
10. Conserver l'erreur et une stratégie de reprise bornée.

## 6. Politique de conflits
- Opération déjà acceptée : réponse idempotente, aucun second effet.
- Version serveur différente : conflit explicite, pas de last-write-wins aveugle.
- Permission révoquée : rejet.
- Ressource clôturée/publiée : rejet selon règle métier.
- Payload invalide : garder le brouillon et expliquer les champs.
- Réponse réseau perdue : réessayer avec la même clé.

Aucun conflit académique ou financier ne doit être fusionné automatiquement sans règle ratifiée.

## 7. Sécurité locale
- Stockage sécurisé et chiffrement via mécanismes de plateforme éprouvés.
- Pas de chiffrement maison.
- Pas de jetons en clair dans le stockage web.
- Expiration et purge à la déconnexion, révocation ou expiration.
- Prévoir appareil partagé, verrouillage et masquage.
- Aucune donnée sensible dans les notifications système.
- Limiter les données à la classe et période nécessaires.
- Documenter le risque de perte ou vol d'appareil.

## 8. UX réseau
Afficher état de connexion, date de dernière synchronisation, brouillons locaux, opérations en attente, conflits et action possible. Ne jamais dire « enregistré sur EduNova » si seule une copie locale existe. Distinguer « brouillon sur cet appareil » de « synchronisé ».

## 9. Tests obligatoires
Coupure avant envoi ; coupure après commit serveur avant réponse ; rejeu ; deux appareils concurrents ; affectation révoquée ; changement de tenant ; déconnexion et purge ; horloge erronée ; stockage saturé ; ancienne version de payload ; fermeture forcée ; identifiant cross-tenant forgé.

## 10. Critères de sortie proposés
Zéro doublon en rejeu ; zéro perte silencieuse ; tous conflits simulés identifiés ; aucun accès après révocation ; états compris par les utilisateurs ; aucune donnée locale non nécessaire. Ce sont des critères cibles, pas des résultats mesurés.