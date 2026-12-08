# EduNova — Architecture fonctionnelle cible V1

**Statut :** proposition non ratifiée.

## 1. Principes
- Le serveur est l'autorité pour identité, tenant, permissions et règles métier.
- Chaque cas d'usage possède un responsable, un contrat et des critères d'acceptation.
- Les modules communiquent par contrats explicites ; pas d'accès direct aux tables d'un autre domaine.
- Les opérations académiques et financières sont traçables et corrigées par workflow versionné ou opération compensatoire.
- Le mode hors ligne est progressif ; aucune mutation silencieuse.
- L'interface doit rester utilisable sur Android d'entrée de gamme et réseau intermittent.
- Une recommandation documentaire n'est pas une règle métier ratifiée.

## 2. Découpage fonctionnel cible

| Domaine | Responsabilité | Acteurs principaux |
|---|---|---|
| Identité & accès | Comptes, sessions, rôles, adhésions, authentification | Tous |
| Établissement | Profil, paramètres, année active | ADMIN, DIRECTION |
| Référentiel académique | Cycles, niveaux, classes, matières, périodes | ADMIN, DIRECTION |
| Dossiers élèves | Identité, responsables liés, historique | Secrétariat, ADMIN, DIRECTION |
| Inscriptions | Inscription annuelle, affectation, transfert, promotion | Secrétariat, direction |
| Pédagogie | Affectations, présences, évaluations, notes | Enseignants, direction |
| Délibérations & bulletins | Contrôle, validation, publication | DIRECTION, ADMIN |
| Finance scolaire | Frais, encaissements, reçus, arriérés | Comptable, caissier, direction |
| Portail parent | Consultation des enfants liés | Parent |
| Portail élève | Consultation des données personnelles autorisées | Élève |
| Notifications | Préférences, événements, envois | Tous selon rôle |
| Audit & conformité | Journaux, conservation, demandes | Personnes habilitées |
| Exploitation | Sauvegarde, restauration, supervision | Opérateur habilité |

Le découpage est logique, pas une obligation de microservices. Pour la V1, privilégier un monolithe modulaire avec frontières applicatives explicites.

## 3. Couches logiques
- Présentation : API HTTP, validation d'entrée, sérialisation, interface web.
- Application : cas d'usage, orchestration, transactions, politiques d'accès.
- Domaine : entités, invariants, règles de calcul, événements métier.
- Infrastructure : base de données, stockage fichiers, messagerie, fournisseurs externes, sauvegardes.

Dépendances : présentation vers application vers domaine. L'infrastructure implémente les ports définis vers l'intérieur. Le domaine ne dépend pas de FastAPI, React ou d'un fournisseur externe.

## 4. Flux de référence

### Inscription
1. Authentifier et résoudre le tenant côté serveur.
2. Rechercher un dossier existant dans ce tenant.
3. Détecter les doublons sans fusion automatique.
4. Vérifier année, classe et règles ratifiées.
5. Créer inscription et affectation dans une transaction.
6. Émettre les événements après commit.
7. Journaliser acteur, tenant, opération et résultat.

### Appel collectif
1. Vérifier l'affectation active de l'acteur.
2. Charger le roster autorisé.
3. Présenter les statuts.
4. Soumettre un lot avec clé d'idempotence et version attendue.
5. Vérifier le lot côté serveur.
6. Enregistrer atomiquement ou retourner les conflits.
7. Tracer les corrections ultérieures.

### Encaissement
1. Vérifier rôle, tenant, élève, dette et devise.
2. Valider montant, référence et devise.
3. Enregistrer sans effacer les opérations antérieures.
4. Générer un reçu vérifiable.
5. Calculer le solde à partir d'un registre cohérent.
6. Journaliser et permettre le rapprochement.

## 5. Contrats transversaux
Toute commande mutante doit prévoir identité et tenant résolus côté serveur, validation des invariants, idempotence si répétition réseau possible, contrôle de concurrence, erreurs stables, audit proportionné et tests d'accès positifs/négatifs.

Un événement interne ne prouve pas la livraison d'une notification externe. Prévoir état d'envoi et reprises bornées.

## 6. Multi-tenant et confidentialité
- Ne jamais faire confiance à un tenant fourni uniquement par le client.
- Vérifier tenant, relation métier et rôle pour chaque lecture et écriture.
- Limiter recherches, exports, fichiers et tâches asynchrones au tenant.
- Un identifiant opaque ne remplace pas l'autorisation.
- Ne pas recopier les données sensibles dans les journaux.
- Appliquer au téléchargement les mêmes contrôles que dans l'interface.

## 7. Documents
Bulletins, reçus et exports doivent provenir d'un état métier validé. Chaque document porte un identifiant, une version, une date, un objet source et des contrôles d'accès. Stockage privé, aucun lien public prévisible. La conservation reste à ratifier.

## 8. Évolution progressive
A. Renforcer frontières, traçabilité, RBAC et tests.  
B. Compléter les parcours web après décisions métier.  
C. Introduire lecture cache et brouillons locaux à faible risque.  
D. Ajouter synchronisation après tests de conflits et sécurité.  
E. Évaluer un service séparé uniquement sur preuve de besoin.

## 9. Décisions bloquantes
Permissions enseignant ; règles de notes et délibération ; devises et corrections financières ; matricule élève ; conservation ; hébergement et sauvegardes ; périmètre hors ligne. Aucune n'est validée par ce document.