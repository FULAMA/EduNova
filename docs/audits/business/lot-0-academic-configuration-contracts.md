# EduNova — Contrats de configuration académique (Lot 0)

Date : 2026-12-14  
Branche : `dev/edunova-completion-2026-12-14`

## 1. Objectif

Compléter la configuration académique initiale sans reconstruire les fonctions déjà présentes et sans introduire une structure scolaire rigide. Ce document distingue les contrats déjà implémentés des écarts restant à traiter.

## 2. État existant vérifié

### Entités et responsabilités

| Concept | État actuel | Responsabilité |
|---|---|---|
| `AcademicClass` | Implémenté | Classe académique tenant-scoped, identifiée par un nom et un état actif |
| `AcademicOption` | Implémenté | Option d'études tenant-scoped, avec nom, code et état actif |
| `ClassOption` | Implémenté | Association tenant-scoped entre une classe et une option |
| `Subject` | Implémenté | Matière et coefficient de référence |
| `ClassSubject` | Implémenté | Matière commune à une classe ou spécifique à une option de cette classe |
| `AcademicYear` / `AcademicPeriod` / `AcademicCalendar` | Implémentés séparément | Temporalité scolaire et calendrier académique |
| `StudentAssignment` | Implémenté séparément | Affectation annuelle d'un élève à une classe |

La classe ne doit pas absorber l'année scolaire ni le dossier de l'élève. L'affectation annuelle reste portée par `StudentAssignment`. Ne pas ajouter un `student.class_id` ou une relation permanente équivalente.

### API existante

| Méthode | Route | Autorisation | Fonction |
|---|---|---|---|
| GET | `/classes` | ADMIN, DIRECTION | Lister les classes du tenant |
| POST | `/classes` | ADMIN | Créer une classe |
| GET | `/academic-catalogues/options` | ADMIN, DIRECTION | Lister les options du tenant |
| POST | `/academic-catalogues/options` | ADMIN | Créer une option |
| GET | `/classes/{class_id}/options` | ADMIN, DIRECTION | Lister les options associées à une classe |
| POST | `/classes/{class_id}/options` | ADMIN | Associer une option à une classe |
| POST | `/classes/{class_id}/subjects` | ADMIN | Associer une matière à la classe, éventuellement à une option précise |

Les routes sont tenant-scoped par le contexte authentifié. Le client ne transmet pas de `tenant_id` dans le corps des créations.

### Interface existante

`ClassesPage` permet déjà :
- de consulter les classes ;
- de créer une classe ;
- de créer une option et son code ;
- d'associer une option à une classe ;
- d'associer une matière à une classe.

Complément livré pendant cette tranche :
- choix facultatif de l'option d'études lors de l'affectation d'une matière ;
- chargement des options réellement associées à la classe sélectionnée ;
- exclusion des associations inactives dans ce sélecteur ;
- indication du périmètre de l'affectation dans le message de confirmation et la liste des opérations récentes.

## 3. Contrats métier à préserver

1. **Isolation tenant :** toutes les recherches et écritures sont filtrées par le tenant authentifié. Les clés étrangères composites doivent empêcher les associations cross-tenant.
2. **Classe annuelle :** une classe est un référentiel de structure ; son affectation à une année scolaire et aux élèves reste portée par les objets d'affectation prévus à cet effet.
3. **Option :** une option appartient à un tenant et son code est unique dans ce tenant, pas globalement entre tous les établissements.
4. **Association :** une option ne peut être liée qu'à une classe du même tenant. Une association déjà existante ne doit pas être créée une deuxième fois.
5. **Matière commune :** `academic_option_id = null` signifie que la matière s'applique au niveau commun de la classe.
6. **Matière spécifique :** un `academic_option_id` non nul doit désigner une option active effectivement associée à la classe.
7. **Autorisation :** ADMIN configure ; DIRECTION consulte les référentiels selon les routes existantes. Le frontend ne remplace jamais les contrôles backend.
8. **Historique :** toute désactivation future doit préserver les affectations et résultats historiques ; ne jamais supprimer en cascade les données pédagogiques.
9. **Pas de frais automatiques :** la configuration académique ou l'inscription ne doit pas créer des charges financières sans règle métier explicitement validée.

## 4. Écarts réels restant à fermer

| ID | Priorité | Écart | Critère de sortie |
|---|---|---|---|
| CFG-01 | P0 | Assistant de mise en service académique | Implémenté dans `frontend/src/features/setup/AcademicSetupPage.tsx` : progression persistée sur année active, calendrier actif, période liée, classes, matières ; options facultatives. Profil établissement et validation métier terrain restent hors périmètre. |
| CFG-02 | P1 | Métadonnées académiques configurables pour représenter les cycles/niveaux lorsque les règles métier sont validées | Le modèle prend en charge les structures des établissements ciblés sans coder en dur une seule nomenclature |
| CFG-03 | P1 | Modifier/désactiver une classe avec règles de protection si elle possède des affectations | Pas de suppression destructive ; historique conservé ; contrôles de dépendances |
| CFG-04 | P1 | Modifier/désactiver une option et gérer son association à une classe | Un code utilisé ou une option référencée ne peut pas être altéré de façon à corrompre l'historique |
| CFG-05 | P1 | Gestion UI des matières communes et spécifiques aux options | L'ADMIN peut consulter les matières affectées, changer leur coefficient selon les règles autorisées et distinguer les matières communes/spécifiques |
| CFG-06 | P1 | Robustesse des doublons de classes pour les noms Unicode | Les règles d'unicité sont identiques dans le use case et au niveau de la persistance, y compris pour les caractères accentués |
| CFG-07 | P1 | Revue de l'API et cohérence des erreurs de conflit | Les conflits renvoient un HTTP 409 avec un message qui décrit précisément la ressource concernée |
| CFG-08 | P0 | Parcours d'admission connecté à la configuration annuelle et aux classes/options | Le secrétariat peut inscrire et affecter un élève sans intervention technique |

## 5. Décisions de conception avant l'assistant de configuration

- L'assistant doit orchestrer les ressources existantes, pas réimplémenter les pages de création.
- Il doit être non destructif et permettre de reprendre une configuration partielle.
- La progression doit être calculée à partir de l'état réellement persisté, jamais d'un indicateur local qui peut diverger de la base.
- Les étapes doivent distinguer « obligatoire pour démarrer » et « facultatif selon le type d'établissement ».
- L'année scolaire, le calendrier et les périodes peuvent varier selon les cycles d'un établissement ; ne pas supposer une période unique pour tous les niveaux.
- Les étapes de configuration n'activent ni ne publient automatiquement une année ou une période sans action explicite de l'ADMIN.
- Toute future évolution de schéma doit être additive, testée sur une base temporaire et compatible avec les règles de préservation des bases locales existantes.

## 6. Anomalie corrigée dans cette tranche

Dans `src/presentation/api/routes/classes.py`, la route d'association classe-option contenait deux clauses identiques `except sqlite3.IntegrityError`. La seconde était inatteignable et la première renvoyait un message concernant un doublon de classe. Le traitement a été ramené à une seule réponse HTTP 409 décrivant correctement le conflit d'association.

## 7. Tests exécutés

- Tests backend ciblés de configuration académique : **32 réussis** sur les sept modules de tests concernés.
- Tests frontend complets : **230 réussis**, répartis sur 49 fichiers.
- Oxlint frontend : **0 erreur, 0 avertissement**.
- TypeScript frontend : `tsc -b` réussi.
- Ruff sur les fichiers Python modifiés : réussi.
- Mypy sur la route API concernée : aucun problème de typage.
- Build frontend de production : réussi (804 modules transformés).
- Avertissements de dépendances dans les tests backend : dépréciations Starlette/httpx et OpenTelemetry, sans échec de test.
- La suite backend complète n'a pas été relancée dans cette tranche ; les 32 tests cités sont ciblés.

## 8. Hors périmètre immédiat

- Ne pas reconstruire les migrations historiques 002/004/005/007/008.
- Ne pas modifier une base existante ni appliquer une migration sur une base utilisateur.
- Ne pas inventer une taxonomie unique « primaire/collège/lycée » au niveau de `AcademicClass` sans validation métier.
- Ne pas démarrer les fonctionnalités Mobile Money, hors ligne, RH ou bibliothèque avant de fermer les parcours d'admission et de travail enseignant.

---
Fin du contrat de configuration académique.
