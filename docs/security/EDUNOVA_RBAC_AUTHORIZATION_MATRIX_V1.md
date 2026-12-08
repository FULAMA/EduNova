# EduNova — Matrice RBAC et stratégie d'autorisation V1

**Statut :** proposition cible non ratifiée. Aucune permission ne change sur la seule base de ce document.

## 1. Modèle d'autorisation
Combiner rôle, tenant actif résolu côté serveur, relation à la ressource, action demandée et état métier. Le rôle seul est insuffisant. Le frontend masque les actions indisponibles, mais le backend refait toujours le contrôle.

## 2. Légende
- A : action proposée sous contrôle des règles métier.
- R : lecture limitée au périmètre métier.
- V : validation distincte de la saisie.
- — : aucun accès par défaut.
- À définir : politique à ratifier.

## 3. Matrice cible indicative

| Ressource | ADMIN | DIRECTION | ACCOUNTANT | CASHIER | TEACHER | PARENT | STUDENT |
|---|---|---|---|---|---|---|---|
| Paramètres établissement | A | À définir | — | — | — | — | — |
| Comptes et rôles | A | À définir | — | — | — | — | — |
| Dossiers élèves | A | R/A délégué | R finance minimal | R finance minimal | R élèves affectés, champs minimaux | R enfants liés | R soi-même |
| Classes et matières | A | R/A | — | — | R affectations propres | — | — |
| Inscriptions | A | A délégué | R minimal | R minimal | — | R statut enfant | R statut personnel |
| Roster | A | R/A à définir | — | — | R classes affectées | R enfant lié si publié | R soi-même |
| Présence | A | V/A à définir | — | — | A classe affectée si ratifié | R enfant lié | R soi-même |
| Notes | A | V/A selon politique | — | — | A matière/classe affectée si ratifié | — | — |
| Publication résultats | A | V | — | — | — | R publié | R publié |
| Frais | A | A | R/A selon délégation | R | — | R enfant | — |
| Encaissement | A | A délégué | A | A caisse assignée | — | Pas d'écriture par défaut | — |
| Correction financière | A | V/A délégué | A délégué | — | — | — | — |
| Bulletins | A | V/A | — | — | R brouillon à définir, limité aux affectations ratifiées | R publié | R publié |
| Fonctions IA pédagogiques | A | A | — | — | — par défaut jusqu'à ratification ; ensuite relation élève/classe/année obligatoire | Résumé du bulletin publié d'un enfant lié | Aucun accès IA hors données propres publiées |
| Export | A habilité | À définir | Finance seulement | Caisse limitée | — par défaut | — | — |
| Audit | A habilité | À définir | Finance propre | Caisse propre | — | — | — |

Ne pas copier cette matrice directement dans les décorateurs d'API. Décomposer par endpoint et action.

## 4. Contrôles obligatoires
1. Deny by default.
2. Isolation stricte du tenant.
3. Relation à la ressource : enseignant limité aux affectations actives.
4. Association parent-enfant vérifiée, jamais basée uniquement sur un nom.
5. Élève limité à ses données publiées.
6. Minimisation des champs par rôle.
7. Saisie distincte de validation et publication.
8. Contrôle des exports, téléchargements et tâches asynchrones.
9. Journalisation des opérations sensibles sans secrets.
10. Révocation de permission appliquée immédiatement.

## 5. Tests négatifs prioritaires

| ID | Tentative | Attendu |
|---|---|---|
| RBAC-001 | Enseignant consulte classe non affectée | Refus |
| RBAC-002 | Enseignant modifie note d'une autre matière | Refus |
| RBAC-003 | Parent remplace identifiant enfant | Refus |
| RBAC-004 | Élève consulte dossier d'un camarade | Refus |
| RBAC-005 | Caissier corrige paiement sans délégation | Refus |
| RBAC-006 | Comptable modifie les rôles | Refus |
| RBAC-007 | Lecture d'un identifiant d'un autre tenant | Refus sans fuite |
| RBAC-008 | Téléchargement fichier d'un autre tenant | Refus |
| RBAC-009 | Rejeu d'une mutation | Aucun doublon |
| RBAC-010 | Action après révocation d'affectation | Refus |
| RBAC-011 | Publication sans droit de validation | Refus |
| RBAC-012 | Export hors périmètre | Refus ou champs exclus |
| RBAC-013 | Enseignant sans TeacherAssignment demande un feedback IA de bulletin | 403/404 ; aucune donnée scolaire retournée |
| RBAC-014 | Enseignant affecté à une autre classe demande un diagnostic de risque | 403/404 |
| RBAC-015 | Enseignant avec affectation inactive demande un feedback IA | 403/404 |
| RBAC-016 | Enseignant affecté à une matière demande le bulletin complet | Décision de périmètre ratifiée ; par défaut refus si l'affectation partielle ne justifie pas l'accès complet |

## 6. Exigences d'implémentation
Centraliser les politiques ; distinguer authentification, rôle, relation et état métier ; tester au niveau API ; couvrir recherche, export, téléchargement et tâches asynchrones ; éviter les erreurs révélant l'existence de ressources étrangères.

## 7. Gate avant changement RBAC
Ratification par une direction pilote, analyse de menace, inventaire des endpoints, tests négatifs, non-régression multi-tenant, validation produit/sécurité et migration contrôlée si nécessaire.

Aucun accès enseignant ou parent supplémentaire n'est autorisé par ce document.