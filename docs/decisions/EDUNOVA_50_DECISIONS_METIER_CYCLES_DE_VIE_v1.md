# 50 décisions métier — Cycles de vie EduNova v1

> **Statut :** document de référence destiné à l'équipe EduNova et à Codex.
> **Source :** prolongement canonique du [Registre des décisions métier](REGISTRE_DECISIONS_METIER_EDUNOVA.md) (décisions 1 à 45) et des [Décisions ratifiées — Autonomie des établissements](DECISIONS_RATIFIEES_AUTONOMIE_ETABLISSEMENTS_2026-11-01.md).
> **Périmètre :** décisions 46 à 50 consignant les cycles de vie formels des entités métier EduNova.
> **Date de rédaction :** 2026-11-22.

## 1. Instructions impératives pour Codex

1. Lire ce document et le registre principal avant toute tâche qui concerne les cycles de vie métier.
2. Les décisions 46 à 50 sont **validées** et s'imposent comme cadre de conception.
3. En cas de contradiction avec le code existant, inspecter et signaler l'écart avant toute modification.
4. Aucune migration, route ou modification de données n'est autorisée implicitement par ce document.
5. Les états et transitions ci-après sont des **contrats de domaine** : toute implémentation doit les respecter fidèlement.
6. Un état figurant dans ce document mais absent du code actuel identifie un écart à combler, pas une liberté d'interprétation.
7. Les transitions non listées sont **interdites** par défaut.
8. Les états terminaux ne permettent aucun retour en arrière sans une procédure explicite documentée.
9. Ce document ne modifie ni ne supprime les décisions 1 à 45 du registre principal.
10. L'existence de ce document n'autorise aucune implémentation sans demande explicite et validation du processus projet.

## 2. Synthèse cartographique

Le tableau suivant récapitule les cinq décisions et leur périmètre :

| Décision | Périmètre | Contexte borné | Entités concernées |
|---|---|---|---|
| D46 — Cycle de vie des comptes et rôles | Identité et tenancy | `identity`, `tenancy` | `User`, `Membership`, `Tenant` |
| D47 — Cycle de vie académique | Années, périodes, inscriptions et affectations | `academic` | `AcademicYear`, `AcademicPeriod`, `Enrollment`, `StudentAssignment`, `Student` |
| D48 — Cycle de vie des dossiers et bulletins | Dossiers, délibérations, bulletins, contestations | `academic` | `StudentAcademicRecord`, `Deliberation`, `ReportCard`, `GradeDispute` |
| D49 — Cycle de vie financier | Obligations, paiements, reçus, contre-écritures | `billing` | `Charge`, `Payment`, `FeeType`, `FeeAssignment`, `CounterEntry` |
| D50 — Cycle de vie des intégrations et notifications | Fournisseurs externes et notifications | `integrations` | `IntegrationProvider`, `Notification` |

## 3. Décision 46 — Cycle de vie des comptes et rôles

**Statut : VALIDÉE**

### 46.1 — Cycle de vie d'un compte utilisateur

Le compte `User` suit un cycle à quatre états. L'état actuel du code n'utilise qu'un booléen `is_active` ; la présente décision formalise les états pour l'évolution future.

```
PENDING ──activate──▶ ACTIVE ──suspend──▶ SUSPENDED ──reactivate──▶ ACTIVE
                        │                     │
                        └──deactivate──▶ DEACTIVATED ◀──deactivate──┘
                                              (terminal)
```

| État | Sémantique | Connexion autorisée | Actions possibles |
|---|---|---|---|
| `PENDING` | Compte créé mais non encore activé (invitation en attente) | Non | `activate()` |
| `ACTIVE` | Compte pleinement opérationnel | Oui | `suspend()`, `deactivate()` |
| `SUSPENDED` | Accès temporairement révoqué (incident sécurité, sanction disciplinaire) | Non | `reactivate()`, `deactivate()` |
| `DEACTIVATED` | Compte définitivement désactivé (terminal) | Non | Aucune (état terminal) |

**Invariants :**

- `DEACTIVATED` est un état terminal : aucune transition sortante n'est autorisée.
- La transition `ACTIVE → SUSPENDED` exige un motif obligatoire et un acteur autorisé (`ADMIN`).
- La transition `SUSPENDED → ACTIVE` exige un acteur autorisé (`ADMIN`) et est tracée.
- La transition vers `DEACTIVATED` exige un acteur autorisé (`ADMIN`) et un motif.
- Le motif, l'acteur et l'horodatage de chaque transition sont conservés dans l'historique d'audit (décision 30).
- Un compte `SUSPENDED` ou `DEACTIVATED` ne peut pas recevoir de nouvelle membership active.
- La MFA reste obligatoire pour les comptes privilégiés (décision 27).

### 46.2 — Cycle de vie d'une membership

La `Membership` relie un `User` à un `Tenant` avec un rôle. Son cycle de vie est distinct de celui du compte.

```
PENDING ──approve──▶ ACTIVE ──suspend──▶ SUSPENDED ──reactivate──▶ ACTIVE
                        │                     │
                        └──revoke──▶ REVOKED ◀──revoke──┘
                                       (terminal)
```

| État | Sémantique | Accès au tenant |
|---|---|---|
| `PENDING` | Rattachement créé en attente de validation par l'établissement | Non |
| `ACTIVE` | Rattachement pleinement effectif | Oui |
| `SUSPENDED` | Accès au tenant temporairement révoqué | Non |
| `REVOKED` | Rattachement définitivement révoqué (terminal) | Non |

**Invariants :**

- `REVOKED` est un état terminal.
- La création d'une membership requiert un acteur autorisé (`ADMIN` ou `DIRECTION` du même tenant).
- La suspension et la révocation requièrent un acteur autorisé (`ADMIN`) et un motif.
- La réactivation requiert un acteur autorisé (`ADMIN`).
- Un compte `SUSPENDED` ou `DEACTIVATED` entraîne la suspension effective de toutes ses memberships `ACTIVE` (effet en cascade côté autorisation, sans modification de l'état de la membership elle-même).
- Le rôle est vérifié côté serveur à chaque requête (décision 32, isolation multi-tenant).
- L'historique des transitions (acteur, date, motif) est conservé de manière non destructible (décision 31).

### 46.3 — Cycle de vie d'un tenant (établissement)

Le `Tenant` suit un cycle à trois états.

```
PROVISIONING ──activate──▶ ACTIVE ──suspend──▶ SUSPENDED ──reactivate──▶ ACTIVE
                               │                     │
                               └──close──▶ CLOSED ◀──close──┘
                                             (terminal)
```

| État | Sémantique |
|---|---|
| `PROVISIONING` | Tenant créé mais configuration initiale incomplète |
| `ACTIVE` | Établissement pleinement opérationnel |
| `SUSPENDED` | Accès temporairement suspendu (non-paiement abonnement, incident) |
| `CLOSED` | Établissement fermé définitivement (terminal) |

**Invariants :**

- `CLOSED` est un état terminal.
- Un tenant `SUSPENDED` bloque toutes les connexions utilisateur sauf `ADMIN` plateforme.
- Un tenant `CLOSED` permet uniquement la consultation en lecture seule des données archivées.
- La fermeture d'un tenant préserve les données (décision 31, cycle de vie des données).
- L'activation, la suspension et la fermeture sont réservées à l'administration technique de la plateforme (décision D2 ratifiée : séparation administration technique / responsabilités métier).

### 46.4 — Rôles canoniques

Les rôles applicables aux memberships sont les suivants. Le code actuel utilise des chaînes simples ; la présente décision fixe l'inventaire canonique.

| Rôle | Contexte | Périmètre |
|---|---|---|
| `ADMIN` | Administration technique de la plateforme | Tous tenants (limité aux opérations techniques) |
| `DIRECTION` | Direction de l'établissement | Tenant-scoped |
| `PROF` | Enseignant | Tenant-scoped, limité aux classes et matières affectées |
| `STUDENT` | Élève | Tenant-scoped, limité à ses propres données |
| `PARENT` | Parent ou responsable autorisé | Tenant-scoped, limité aux enfants associés |
| `ACCOUNTANT` | Comptable | Tenant-scoped, limité au contexte financier |
| `CASHIER` | Caissier | Tenant-scoped, limité aux encaissements |

**Invariants :**

- Un compte n'a qu'un rôle ou contexte actif à la fois par tenant (décision 14).
- Le changement de rôle d'une membership est une action tracée et réservée à `ADMIN` ou `DIRECTION`.
- Les permissions dépendent du contexte actif et ne se cumulent pas (décision 14).
- `PARENT` seul ne suffit pas pour autoriser une association ou consultation : le contrôle reste côté serveur (PAR-REL-04 ratifiée).

## 4. Décision 47 — Cycle de vie académique

**Statut : VALIDÉE**

### 47.1 — Cycle de vie d'une année scolaire

L'`AcademicYear` suit un cycle à trois états, déjà implémenté dans le code par `AcademicYearStatus`.

```
DRAFT ──activate──▶ ACTIVE ──close──▶ CLOSED
                       │                    (terminal)
                       └──(une seule année ACTIVE par tenant en V1, décision D1 ratifiée)
```

| État | Sémantique |
|---|---|
| `DRAFT` | Année créée en préparation, non encore ouverte |
| `ACTIVE` | Année en cours, inscriptions et saisie autorisées |
| `CLOSED` | Année clôturée (terminal) |

**Invariants :**

- `CLOSED` est un état terminal.
- Une seule année `ACTIVE` par tenant en V1 (décision D1 ratifiée — choix A).
- Les années `CLOSED` restent consultables en lecture seule.
- L'activation nécessite `ADMIN` ou `DIRECTION`.
- La clôture nécessite `ADMIN` ou `DIRECTION` et exige que toutes les périodes soient clôturées.
- Une année `CLOSED` ne peut plus recevoir de nouvelles inscriptions ou modifications de dossiers.

### 47.2 — Cycle de vie d'une période académique

L'`AcademicPeriod` n'a actuellement pas de champ de statut. La présente décision formalise son cycle.

```
DRAFT ──activate──▶ ACTIVE ──close──▶ CLOSED
                       │                    (terminal)
                       └──(chevauchement permis uniquement entre calendriers/programmes distincts, décision D3 ratifiée)
```

| État | Sémantique |
|---|---|
| `DRAFT` | Période préparée, non encore ouverte |
| `ACTIVE` | Période en cours, saisie des notes et évaluations autorisée |
| `CLOSED` | Période clôturée (terminal) |

**Invariants :**

- `CLOSED` est un état terminal.
- Les périodes d'un même calendrier ne se chevauchent pas (décision D3 ratifiée — choix B).
- Le chevauchement est autorisé uniquement entre calendriers ou programmes distincts explicitement identifiés.
- Une période `CLOSED` verrouille la saisie des notes, mais permet la consultation et la correction versionnée (décision 3).
- L'activation et la clôture nécessitent `ADMIN` ou `DIRECTION`.
- La politique académique applicable est fixée à l'ouverture de la période et sa version est conservée (décision 2).

### 47.3 — Cycle de vie d'une inscription (Enrollment)

L'`Enrollment` suit un cycle à quatre états, implémenté par `EnrollmentStatus`.

```
                 ┌──internal_transfer──▶ INTERNAL_TRANSFER (terminal)
                 │                         + nouvelle Enrollment ACTIVE
ACTIVE ──────────┼──external_transfer──▶ TRANSFERRED (terminal)
                 │
                 ├──withdraw──▶ WITHDRAWN (terminal)
                 │
                 └──graduate──▶ GRADUATED (terminal)
```

| État | Sémantique |
|---|---|
| `ACTIVE` | Élève inscrit et scolarisé dans la classe pour l'année |
| `INTERNAL_TRANSFER` | Inscription clôturée à la suite d’un changement de classe dans le même établissement (terminal pour cette inscription) |\n| `TRANSFERRED` | Inscription clôturée à la suite d’un transfert vers un autre établissement (terminal pour cette inscription) |
| `GRADUATED` | Élève a terminé l'année avec succès (terminal) |
| `WITHDRAWN` | Élève s'est désinscrit (terminal) |

**Invariants :**

- `INTERNAL_TRANSFER`, `TRANSFERRED`, `GRADUATED` et `WITHDRAWN` sont des états terminaux pour cette inscription.\n- Un changement de classe interne clôture l’ancienne inscription en `INTERNAL_TRANSFER` et crée atomiquement une nouvelle inscription `ACTIVE`.\n- `TRANSFERRED` est réservé au départ vers un autre établissement et exige une provenance réelle ; il ne doit jamais servir à représenter un changement de classe interne.
- Les anciennes lignes `TRANSFERRED` sans provenance ne sont pas requalifiées automatiquement : leur contexte historique doit être vérifié avant toute correction de données.
- Un transfert crée une **nouvelle** inscription `ACTIVE` ; l'ancienne devient `TRANSFERRED` (les résultats antérieurs ne sont pas recalculés — décision 12).
- `TRANSFERRED` exige la provenance (`previous_establishment`) pour les transferts interétablissements (décision 17).
- Les anciens résultats ne sont pas recalculés automatiquement selon les règles du nouvel établissement (décision 12).
- La reconnaissance des résultats suit une procédure autorisée et conserve la provenance (décision 17).
- Une seule inscription `ACTIVE` par élève et par année scolaire dans un tenant.

### 47.4 — Cycle de vie d'une affectation élève-classe (StudentAssignment)

La `StudentAssignment` suit un cycle à quatre états, implémenté par `StudentAssignmentStatus`.

```
DRAFT ──activate──▶ ACTIVE ──close──▶ CLOSED (terminal)
   │
   └──cancel──▶ CANCELLED (terminal)
```

| État | Sémantique | Champ obligatoire |
|---|---|---|
| `DRAFT` | Affectation préparée, non encore active | `closed_at = None` |
| `ACTIVE` | Affectation en cours | `closed_at = None` |
| `CLOSED` | Affectation clôturée normalement en fin de période | `closed_at` obligatoire |
| `CANCELLED` | Affectation annulée (erreur, changement) | `closed_at` obligatoire |

**Invariants :**

- `CLOSED` et `CANCELLED` sont des états terminaux.
- Les états non terminaux doivent avoir `closed_at = None`.
- Les états terminaux doivent avoir `closed_at` renseigné.
- L'activation nécessite `ADMIN` ou `DIRECTION`.
- L'annulation nécessite un motif et un acteur autorisé.

### 47.5 — Cycle de vie d'un élève (Student)

L'entité `Student` utilise actuellement un booléen `active`. La présente décision formalise le cycle.

```
ENROLLED ──(active=True)──▶ actif
   │
   ├──suspend──▶ SUSPENDED (scolarité interrompue temporairement)
   │                 └──reactivate──▶ ENROLLED
   │
   ├──graduate──▶ GRADUATED (a terminé son parcours, terminal)
   │
   └──withdraw──▶ WITHDRAWN (désinscription définitive, terminal)
```

| État | Sémantique |
|---|---|
| `ENROLLED` | Élève scolarisé activement |
| `SUSPENDED` | Scolarité temporairement interrompue (sanction, absence prolongée) |
| `GRADUATED` | Élève a terminé son parcours dans l'établissement (terminal) |
| `WITHDRAWN` | Élève désinscrit définitivement (terminal) |

**Invariants :**

- `GRADUATED` et `WITHDRAWN` sont des états terminaux.
- La suspension nécessite `ADMIN` ou `DIRECTION` et un motif.
- La réactivation nécessite `ADMIN` ou `DIRECTION`.
- Un élève `SUSPENDED` ou `WITHDRAWN` ne peut pas recevoir de nouvelles notes, mais ses résultats historiques sont conservés.
- L'identification interne EduNova et le matricule facultatif s'appliquent (décision 45 ratifiée — choix A).
- La détection des doublons s'effectue dans le même tenant sur prénom et nom après normalisation Unicode NFKC ; l'avertissement ne bloque pas la création (décision 45).

### 47.6 — Cycle de vie des entités de configuration académique

Les entités `AcademicClass`, `AcademicOption`, `Subject`, `ClassSubject` et `ClassOption` suivent un cycle binaire simplifié :

```
ACTIVE ◀──(active=True)──┘
   │
   └──deactivate──▶ INACTIVE (réversible)
```

**Invariants :**

- La désactivation est réversible : une entité `INACTIVE` peut être réactivée.
- La désactivation n'entraîne pas la suppression : l'historique et les références sont préservés.
- Une entité `INACTIVE` n'apparaît pas dans les sélections pour de nouvelles affectations, mais reste consultable.
- La désactivation d'un `Subject` ou d'une `AcademicClass` n'affecte pas les `ClassSubject` ou affectations existantes déjà créées.
- Les coefficients s'appuient sur les modèles officiels applicables ; les adaptations sont versionnées et traçables (décision 11).

## 5. Décision 48 — Cycle de vie des dossiers et bulletins

**Statut : VALIDÉE**

### 48.1 — Cycle de vie d'un dossier académique (StudentAcademicRecord)

Le `StudentAcademicRecord` suit un cycle à deux états avec versionnement, implémenté par `AcademicRecordStatus`.

```
DRAFT ──validate──▶ VALIDATED
  │                     │
  │                     └──create_new_version──▶ (nouveau DRAFT, l'ancien reste VALIDATED avec sa version)
  │
  └──with_subject_result──▶ DRAFT (incrément de version)
```

| État | Sémantique |
|---|---|
| `DRAFT` | Dossier en cours de saisie, modifiable |
| `VALIDATED` | Dossier validé, non modifiable directement |

**Invariants :**

- Un dossier `VALIDATED` ne peut pas être modifié directement (décision 3).
- Toute correction d'un dossier `VALIDATED` crée une nouvelle version avec auteur, horodatage et motif obligatoire (décision 3).
- L'ajout de résultats par matière n'est autorisé qu'en état `DRAFT`.
- Chaque version conserve la politique de calcul et les coefficients utilisés (décisions 2 et 11).
- Une note manquante est distincte d'un zéro (décision 6).
- Les résultats provisoires sont identifiés comme tels ; les résultats ne deviennent officiels qu'aux conditions de complétude prévues (décision 6).

### 48.2 — Cycle de vie d'une délibération (Deliberation)

La `Deliberation` formalise la décision académique. Le code actuel utilise une chaîne `"PREPARED"` ; la présente décision formalise le cycle.

```
PREPARED ──validate──▶ VALIDATED ──use_in_report──▶ ISSUED
             │                │
             │                └──amend──▶ (nouvelle version PREPARED, l'ancienne conserve son statut)
             │
             └──reject──▶ REJECTED (terminal)
```

| État | Sémantique | Champs obligatoires |
|---|---|---|
| `PREPARED` | Délibération préparée par un acteur autorisé | `created_by`, `created_at` |
| `VALIDATED` | Délibération validée, prête pour publication | `validated_by`, `validated_at` |
| `ISSUED` | Délibération utilisée dans un bulletin officiellement publié | Liée au `ReportCard` |
| `REJECTED` | Délibération rejetée (terminal) | Motif obligatoire |

**Invariants :**

- `REJECTED` est un état terminal.
- `ISSUED` ne peut pas être modifié : toute correction crée une nouvelle version de délibération et un nouveau bulletin (décision 8).
- La validation nécessite `ADMIN` ou `DIRECTION` (décision BUL-TECH-02).
- La décision (`ADMITTED`, `CONDITIONAL`, `FAILED`) est calculée par le `DeliberationEngine` selon la `AcademicPolicy` versionnée.
- La délibération est liée au dossier académique, à sa version, à la période et au profil utilisés (BUL-PUB-01).

### 48.3 — Cycle de vie d'un bulletin (ReportCard)

Le `ReportCard` suit un cycle à trois états, implémenté par `ReportCardStatus`.

```
DRAFT ──publish──▶ ISSUED ──supersede──▶ SUPERSEDED (terminal)
                       │
                       └──(correction : nouveau ReportCard DRAFT → ISSUED, l'ancien devient SUPERSEDED)
```

| État | Sémantique | Champs obligatoires |
|---|---|---|
| `DRAFT` | Bulletin préparé depuis une délibération validée, non encore publié | `snapshot`, `snapshot_hash` |
| `ISSUED` | Bulletin officiellement publié | `issued_at`, `issued_by` |
| `SUPERSEDED` | Bulletin remplacé par une version corrigée (terminal) | `previous_report_card_id` |

**Invariants :**

- `SUPERSEDED` est un état terminal.
- La publication exige une délibération persistée et versionnée (BUL-PUB-01).
- Le bulletin est un PDF rendu depuis un snapshot immuable (BUL-DOC-01).
- Le snapshot est protégé par un hash SHA-256 (`snapshot_hash`).
- La correction d'un bulletin `ISSUED` crée une nouvelle version avec un `report_version` supérieur ; l'ancien reçoit `SUPERSEDED` et `previous_report_card_id` est renseigné (BUL-COR-01, décision 8).
- `ADMIN` et `DIRECTION` peuvent préparer, publier et corriger (BUL-TECH-02).
- Les élèves et parents ne consultent que les bulletins `ISSUED` ; les versions `SUPERSEDED` ne sont pas exposées dans le portail élève (BUL-TECH-03, décision 16).
- La consultation des bulletins par les parents nécessite une association validée dans le tenant actif (PAR-REL-06 ratifiée).
- La révocation d'un bulletin `ISSUED` est distincte du remplacement `SUPERSEDED` et reste une décision séparée (BUL-TECH-04).
- Le stockage, la rétention et l'audit du PDF restent à décider (BUL-TECH-05, BUL-TECH-06).

### 48.4 — Cycle de vie d'une contestation de note (GradeDispute)

La `GradeDispute` suit un cycle à quatre états, implémenté par `GradeDisputeStatus`.

```
SUBMITTED ──start_review──▶ UNDER_REVIEW ──resolve(ACCEPTED)──▶ ACCEPTED (terminal)
              │                    │
              │                    └──resolve(REJECTED)──▶ REJECTED (terminal)
              │
              └──resolve(ACCEPTED|REJECTED)──▶ (résolution directe sans revue formelle)
```

| État | Sémantique | Champs obligatoires |
|---|---|---|
| `SUBMITTED` | Contestation soumise par un acteur autorisé | `submitted_by`, `submitted_at`, `reason` |
| `UNDER_REVIEW` | Contestation en cours de révision | `reviewed_by`, `reviewed_at` |
| `ACCEPTED` | Contestation acceptée, correction approuvée (terminal) | `resolved_at`, `resolution_notes` |
| `REJECTED` | Contestation rejetée (terminal) | `resolved_at`, `resolution_notes` |

**Invariants :**

- `ACCEPTED` et `REJECTED` sont des états terminaux.
- Une contestation ne modifie jamais automatiquement une note (décision 18).
- Toute correction approuvée est versionnée (décision 18).
- La résolution nécessite un acteur autorisé (`ADMIN`, `DIRECTION` ou enseignant de la matière selon configuration).
- Le motif de la contestation et les notes de résolution sont obligatoires et tracés.

## 6. Décision 49 — Cycle de vie financier

**Statut : VALIDÉE**

### 49.1 — Cycle de vie d'une obligation (Charge)

La `Charge` représente l'obligation financière d'un élève. Le code actuel utilise une chaîne `"OPEN"` ; la présente décision formalise le cycle.

```
OPEN ──settle──▶ SETTLED (entièrement payée)
  │
  ├──partial_payment──▶ PARTIALLY_PAID ──settle──▶ SETTLED
  │                         │
  │                         └──(reste dû > 0)
  │
  ├──cancel──▶ CANCELLED (terminal)
  │
  └──write_off──▶ WRITTEN_OFF (abandon de créance, terminal)
```

| État | Sémantique |
|---|---|
| `OPEN` | Obligation ouverte, aucun paiement confirmé |
| `PARTIALLY_PAID` | Paiement(s) partiel(s) confirmé(s), solde restant dû |
| `SETTLED` | Obligation entièrement couverte par des paiements confirmés (terminal) |
| `CANCELLED` | Obligation annulée avant tout paiement (terminal) |
| `WRITTEN_OFF` | Créance abandonnée après autorisation (terminal) |

**Invariants :**

- `SETTLED`, `CANCELLED` et `WRITTEN_OFF` sont des états terminaux.
- Les paiements partiels sont pris en charge (décision 19).
- Le barème est configurable et versionné ; la modification du barème ne change pas silencieusement les obligations déjà établies (décision 20).
- Les réductions et exonérations nécessitent autorisation, motif et historique (décision 20).
- L'annulation nécessite une autorisation distincte (décision 21).
- L'abandon de créance nécessite `ADMIN` ou `DIRECTION` et un motif.
- Les arriérés sont calculés à partir des obligations et paiements confirmés (décision 22).

### 49.2 — Cycle de vie d'un paiement (Payment)

Le `Payment` suit un cycle à quatre états. Le code actuel n'a pas d'enum formel pour le statut.

```
PENDING ──confirm──▶ CONFIRMED ──correct──▶ CORRECTED (contre-écriture, terminal)
            │
            └──reject──▶ REJECTED (terminal)
```

| État | Sémantique | Champs obligatoires |
|---|---|---|
| `PENDING` | Paiement saisi mais non encore confirmé | `idempotency_key` |
| `CONFIRMED` | Paiement confirmé, reçu émis | `recorded_by`, `recorded_at`, `receipt_number` |
| `CORRECTED` | Paiement corrigé par contre-écriture (terminal) | Lien vers la contre-écriture, motif |
| `REJECTED` | Paiement rejeté (terminal) | Motif |

**Invariants :**

- `CORRECTED` et `REJECTED` sont des états terminaux.
- Un paiement confirmé n'est jamais supprimé ni écrasé (FIN-COR-01, décision 19).
- Une correction se fait par contre-écriture traçable, liée au paiement original, avec motif, auteur, date et contrôle de concurrence (FIN-COR-01).
- Un paiement `PENDING` ne constitue pas un reçu définitif (décision 22).
- L'idempotence est garantie par `idempotency_key` : une même clé ne produit qu'un seul paiement.
- La confirmation est contrôlée ; les annulations nécessitent une autorisation distincte (décision 21).
- USD et CDF restent séparés ; toute conversion est explicite et traçable (décision 19).
- Le surpaiement confirmé devient un crédit traçable au compte de l'élève, par devise, sans compensation USD/CDF implicite (décision D5 ratifiée — choix B).

### 49.3 — Cycle de vie d'un reçu

Le reçu est généré à partir d'un paiement `CONFIRMED`.

```
ISSUED ──correct──▶ AMENDED (le reçu original reste consultable, une contre-écriture est tracée)
```

| État | Sémantique |
|---|---|
| `ISSUED` | Reçu émis à la confirmation du paiement |
| `AMENDED` | Reçu corrigé suite à une contre-écriture (le reçu original reste consultable) |

**Invariants :**

- Le reçu reste consultable et traçable (FIN-REC-01).
- Une contre-écriture ne supprime pas le reçu original (FIN-REC-01).
- Le reçu est générable et téléchargeable en PDF (FIN-REC-01).
- Le stockage, la rétention et la conformité légale du PDF restent à confirmer (FIN-REC-01 — réserves).
- La numérotation des reçus est une séquence par tenant et par exercice financier, avec unicité et allocation transactionnelle (décision D6 ratifiée — choix A).

### 49.4 — Cycle de vie d'un type de frais (FeeType)

Le `FeeType` est versionné. Son cycle de vie combine statut et versionnement.

```
DRAFT ──activate──▶ ACTIVE ──revise──▶ (nouvelle version ACTIVE, l'ancienne devient SUPERSEDED)
                       │
                       └──deactivate──▶ INACTIVE (réversible)
```

| État | Sémantique |
|---|---|
| `DRAFT` | Type de frais en préparation |
| `ACTIVE` | Type de frais applicable |
| `SUPERSEDED` | Type de frais remplacé par une nouvelle version (terminal pour cette version) |
| `INACTIVE` | Type de frais désactivé (réversible) |

**Invariants :**

- `SUPERSEDED` est un état terminal pour cette version.
- La modification du barème ne change pas silencieusement les obligations déjà établies (décision 20).
- Chaque `FeeAssignment` capture la version du `FeeType` au moment de l'affectation (`fee_type_version`).
- Les obligations sont individualisées par élève (décision 20).
- L'activation et la désactivation nécessitent `ADMIN` ou `DIRECTION`.

### 49.5 — Rôles financiers canoniques

| Rôle | Périmètre financier |
|---|---|
| `DIRECTION` | Consultation, validation, annulation, abandon de créance |
| `ACCOUNTANT` | Consultation, saisie, correction par contre-écriture |
| `CASHIER` | Encaissement, émission de reçus |

**Invariants :**

- La finance est accessible à la direction et aux rôles `ACCOUNTANT` ou `CASHIER` explicitement affectés au tenant (FIN-ROLE-01).
- Le contrôle est côté serveur (FIN-ROLE-01).
- La confirmation des paiements est contrôlée ; les annulations nécessitent une autorisation distincte (décision 21).
- Les opérations sont auditées avec permissions explicites et portée limitée à l'établissement (décision 21).
- Le tableau de bord promoteur affiche frais attendus, paiements confirmés, soldes dus, arriérés et reçus par période, avec USD et CDF séparés (décision 23).

## 7. Décision 50 — Cycle de vie des intégrations et notifications

**Statut : VALIDÉE**

### 50.1 — Cycle de vie d'un fournisseur d'intégration (IntegrationProvider)

L'`IntegrationProvider` suit un cycle à quatre états, implémenté par `ProviderStatus`.

```
DISABLED ──enable──▶ ENABLED ──suspend──▶ SUSPENDED ──enable──▶ ENABLED
              │           │                    │
              │           └──disable──▶ DISABLED ◀──disable──┘
              │
              └──(erreur détectée)──▶ ERROR ──enable──▶ ENABLED
                                        │
                                        └──disable──▶ DISABLED
```

| État | Sémantique |
|---|---|
| `DISABLED` | Fournisseur désactivé, n'émet ni ne reçoit |
| `ENABLED` | Fournisseur opérationnel |
| `SUSPENDED` | Fournisseur temporairement suspendu (incident, maintenance) |
| `ERROR` | Fournisseur en état d'erreur détecté |

**Invariants :**

- `ENABLED` est le seul état où le fournisseur traite activement les requêtes.
- La suspension nécessite `ADMIN` et un motif.
- L'état `ERROR` est positionné automatiquement par le système lors d'un échec détecté.
- La transition `ERROR → ENABLED` nécessite une intervention manuelle (`ADMIN`).
- La configuration (`config`, `webhook_url`, `webhook_secret`) est protégée et réservée à `ADMIN`.
- L'isolation multi-tenant s'applique : chaque fournisseur est tenant-scoped (décision 32).

### 50.2 — Cycle de vie d'une notification (Notification)

La `Notification` suit un cycle à cinq états, implémenté par `NotificationStatus`.

```
PENDING ──send──▶ SENT ──deliver──▶ DELIVERED (terminal)
   │                │
   │                └──fail──▶ FAILED (terminal)
   │
   ├──retry──▶ RETRYING ──send──▶ SENT
   │                │
   │                └──fail──▶ FAILED (terminal)
   │
   └──fail──▶ FAILED (terminal)
```

| État | Sémantique |
|---|---|
| `PENDING` | Notification en attente d'envoi |
| `SENT` | Notification envoyée au fournisseur, acquittée |
| `DELIVERED` | Notification délivrée au destinataire (terminal) |
| `FAILED` | Échec définitif d'envoi ou de délivrance (terminal) |
| `RETRYING` | Nouvelle tentative programmée après un échec temporaire |

**Invariants :**

- `DELIVERED` et `FAILED` sont des états terminaux.
- Le nombre de nouvelles tentatives est limité et configurable.
- Les notifications sont configurables par événement, rôle, destinataire et canal (décision 24).
- La traçabilité, les préférences et la confidentialité sont assurées (décision 24).
- L'échec d'envoi est distingué de la livraison lorsque l'information est disponible (décision 24).
- Aucune donnée sensible n'est transmise à un destinataire non autorisé (décision 24).
- Le canal (`EMAIL`, `SMS`, `PUSH`, `IN_APP`) et la priorité (`LOW`, `NORMAL`, `HIGH`, `URGENT`) sont déterminés par l'événement métier et la configuration.

### 50.3 — Types de fournisseurs canoniques

| Type | Fournisseurs supportés | V1 |
|---|---|---|
| `NOTIFICATION` | Brevo, Courier | Oui |
| `PUSH` | Firebase | Oui |
| `PAYMENT` | Stripe, Flutterwave | Non (saisie interne uniquement en V1, décision D8 historique) |
| `CALENDAR` | Google Calendar | Non |
| `LMS` | Google Classroom, Moodle | Non |
| `VIRTUAL_CLASSROOM` | Jitsi | Non |
| `ANALYTICS` | PostHog | Non |

**Invariants :**

- L'activation d'un fournisseur de paiement externe n'est pas autorisée en V1 (saisie interne uniquement).
- L'intégration d'un fournisseur externe nécessite secrets, webhooks, idempotence externe et tests d'intégration (décision D8 historique).
- L'inventaire des dépendances est tenu à jour, les versions verrouillées et les vulnérabilités scannées (décision 37).

## 8. Matrice de cohérence avec les décisions existantes

| Décision cycle de vie | Décisions du registre référencées | Décisions ratifiées référencées | Décisions canoniques référencées |
|---|---|---|---|
| D46 (comptes et rôles) | 13, 14, 26, 27, 28, 30, 31, 32, 38 | D2 (séparation admin technique/métier) | — |
| D47 (cycle académique) | 2, 3, 6, 10, 11, 12, 15, 17, 45 | D1 (une année ACTIVE), D3 (chevauchement), D4 (identification), D10 (parent/responsable) | BUL-CAL-01, BUL-PROF-01, BUL-SCOPE-01 |
| D48 (dossiers et bulletins) | 3, 6, 7, 8, 9, 16, 18, 30 | D7 (publication/correction), D8 (versions remplacées), D9 (révocation) | BUL-PUB-01, BUL-COR-01, BUL-CALC-01, BUL-DOC-01, BUL-TECH-02 à BUL-TECH-06 |
| D49 (cycle financier) | 19, 20, 21, 22, 23, 30 | D5 (surpaiement → crédit), D6 (numérotation reçus) | FIN-ROLE-01, FIN-COR-01, FIN-REC-01 |
| D50 (intégrations et notifications) | 24, 25, 32, 37 | — | — |

## 9. Écarts entre le code actuel et les décisions

Les écarts suivants identifient des travaux d'implémentation futurs. Leur présence dans ce document ne constitue pas une autorisation d'implémenter.

| Écart | Entité concernée | Code actuel | Cible (décision) |
|---|---|---|---|
| Statut `User` est un booléen | `User` | `is_active: bool` | Enum à 4 états (D46.1) |
| Pas d'enum de statut `Membership` | `Membership` | `active: bool` | Enum à 4 états (D46.2) |
| Pas d'enum de statut `Tenant` | `Tenant` | `active: bool` | Enum à 4 états (D46.3) |
| Rôles en chaînes simples | `User`, `Membership` | `str` sans enum centralisé | Inventaire canonique D46.4 |
| Pas d'enum de statut `AcademicPeriod` | `AcademicPeriod` | Aucun champ de statut | Enum à 3 états (D47.2) |
| `Student` est un booléen | `Student` | `active: bool` | Enum à 4 états (D47.5) |
| `Deliberation.status` est une chaîne | `Deliberation` | `str` défaut `"PREPARED"` | Enum à 4 états (D48.2) |
| Pas de méthode `supersede()` sur `ReportCard` | `ReportCard` | Transition non implémentée | Méthode de domaine (D48.3) |
| Statut `Charge` est une chaîne | `Charge` | `str` défaut `"OPEN"` | Enum à 5 états (D49.1) |
| Statut `Payment` est une chaîne | `Payment` | `str` sans enum | Enum à 4 états (D49.2) |
| `FeeType` n'a pas de cycle formel | `FeeType` | `str` pour statut | Enum à 4 états (D49.4) |

## 10. État documentaire

Ce fichier consigne les décisions de cycle de vie. Son existence n'autorise aucune modification implicite du code, des migrations ou des bases de données. Toute implémentation est une tâche distincte, à demander et valider explicitement selon le processus de revue du projet.

Les décisions 46 à 50 ne remplacent ni ne modifient les décisions 1 à 45 du registre principal. Elles les prolongent en formalisant les cycles de vie des entités métier.
