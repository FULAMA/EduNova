# EduNova — Phase 2G-B : validation complémentaire

**Date :** 18 décembre 2026  
**Workspace :** E:\EduNova-adr-implementation  
**Branche :** codex/adr-002-003-004-implementation  
**HEAD :** 23baf6ec8cd4a2b5b513c68a9503ace74ce03665  
**Verdict du lot B : PASS WITH CONDITIONS**

## 1. Résumé

Les vérifications HTTP manquantes ont été ajoutées sur bases SQLite en mémoire. Elles couvrent les règles de transition, la portée tenant, le rapprochement d’identité, les permissions des huit profils, les erreurs de version et une panne injectée après l’écriture de l’élève pour vérifier l’atomicité de la conversion.

Le schéma PostgreSQL a été exercé sur un cluster PostgreSQL 17 temporaire lié à localhost : création neuve au schéma 092 et mise à niveau synthétique 091→092. Le cluster a été arrêté après les essais.

Les deux avertissements React de synchronisation d’état dans un effet ont été supprimés en déplaçant la sélection et la remise à zéro du formulaire dans les actions de sélection utilisateur. Un test de composant couvre maintenant la sélection d’un brouillon et l’ouverture d’une nouvelle candidature.

**Résultats finaux :** 14 tests backend ciblés réussis, 3 tests frontend réussis, lint ciblé sans avertissement, TypeScript réussi, installation PostgreSQL neuve et upgrade 091→092 réussis.

## 2. Traçabilité V01–V16

Le rapport de validation précédent présent dans le dépôt énumère des critères 1 à 12 et une liste de cas manquants, mais ne définit pas de registre intitulé V01–V16. Pour garder une trace explicite des lacunes, voici les 16 vérifications couvrant les écarts précédemment identifiés :

| ID | Vérification | Résultat |
|---|---|---|
| V01 | Classe cible absente de la politique d’admission | PASS — refus HTTP 409 |
| V02 | Option invalide/non affectée à la classe | PASS — refus HTTP 409 |
| V03 | Soumission avec version périmée | PASS — refus HTTP 409 |
| V04 | Rejeu de soumission après transition | PASS — refus HTTP 409 |
| V05 | Annulation motivée et événement d’audit | PASS |
| V06 | Conversion d’une candidature annulée | PASS — refus HTTP 409 |
| V07 | Expiration déclenchée lorsque la politique l’autorise | PASS — un dossier expiré |
| V08 | Conversion d’une candidature expirée | PASS — refus HTTP 409 |
| V09 | Refus sans motif | PASS — refus de validation HTTP 422 |
| V10 | Refus motivé et conversion d’un dossier refusé | PASS — décision enregistrée, conversion rejetée |
| V11 | Lecture d’une candidature depuis un autre tenant | PASS — HTTP 404 |
| V12 | Dépôt de document sur une candidature d’un autre tenant | PASS — HTTP 404 |
| V13 | Rapprochement avec l’identifiant d’un élève d’un autre tenant | PASS — HTTP 404 |
| V14 | Rapprochement avec un élève du tenant dont le nom ne correspond pas | PASS — HTTP 409 |
| V15 | Création d’un nouvel élève malgré un homonyme, sans justification | PASS — HTTP 422; le motif explicite est ensuite accepté |
| V16 | Panne après insertion de l’élève, rollback, puis reprise/idempotence | PASS — aucune ligne partielle, reprise réussie, rejeu sans duplication |

## 3. Permissions

Le test de matrice exerce les profils ADMIN, DIRECTION, SECRETARIAT, TEACHER, ACCOUNTANT, CASHIER, PARENT et STUDENT sur lecture et modification de politique, lecture/création de candidature, acceptation, refus, conversion, dépôt et vérification de pièce.

Résultat observé : ADMIN et DIRECTION peuvent gérer la politique et décider/convertir; SECRETARIAT peut consulter et préparer les dossiers et pièces; les autres profils reçoivent 403 sur les opérations d’admission. Les opérations autorisées sont également menées jusqu’à la validation métier ou à une ressource absente, afin de distinguer un refus d’autorisation d’un résultat métier.

Cela valide les routes d’admission examinées, pas toutes les routes de l’ERP ni la matrice globale de sécurité.

## 4. Transaction et reprise

Le test injecte une erreur immédiatement après l’insertion de la ligne élève, avant l’inscription et l’affectation. La route répond 503; les requêtes de contrôle ne trouvent ni élève ni inscription et la candidature reste acceptée, non convertie. Une deuxième tentative réussit; son rejeu retourne déjà converti sans créer une seconde inscription.

Le test d’intégration d’admission existant injecte également une erreur dans la persistance d’inscription/affectation et vérifie le rollback, le retry, l’idempotence et l’audit de conversion.

## 5. PostgreSQL isolé

L’exécutable local PostgreSQL 17 a été utilisé avec un répertoire de cluster distinct sous le dossier Temp Windows et un port éphémère sur 127.0.0.1. Les ports 5432 et 5433 des instances déjà actives n’ont pas été utilisés.

1. **Installation fraîche :** PostgreSQLDatabase.initialize() a créé le schéma 092, avec admission_applications présente.
2. **Upgrade 091→092 :** une base jetable de schéma 091 a été préparée à partir du DDL PostgreSQL généré, en excluant les objets admission 092 et en restaurant l’ancienne contrainte de rôle des invitations. L’initialiseur a ensuite appliqué 092; la table d’admission et le rôle SECRETARIAT étaient présents dans le schéma final.

Cette preuve porte sur la génération et l’application du schéma. Les workflows d’admission et leurs transactions métier restent testés sur SQLite en mémoire; aucune campagne complète des repositories métier sur PostgreSQL n’a été faite.

Le serveur temporaire est arrêté et le port éphémère ne répond plus. Le répertoire de données reste dans :

C:\Users\Ir FLM\AppData\Local\Temp\edunova-phase2gb-validation-23baf6e

Le contrôle automatique a bloqué la suppression récursive de ce répertoire avec le motif générique « blocked by policy ». Je n’ai pas contourné ce refus. Les fichiers temporaires demeurent donc présents, sans serveur actif, et peuvent être supprimés par l’utilisateur.

## 6. Interface admissions

Dans AdmissionsPage.tsx, la mise à jour du formulaire dépend maintenant de l’action de sélection du dossier ou d’ouverture d’une nouvelle candidature, plutôt que d’effets qui synchronisaient les mêmes états. La sélection vide efface aussi immédiatement les pièces, règles et événements affichés.

Le nouveau test de composant confirme qu’un brouillon sélectionné charge le prénom/nom dans le formulaire puis que « Nouvelle » vide le formulaire et le panneau de détail. Le lint ciblé termine sans avertissement React.

## 7. Vérifications exécutées

| Vérification | Résultat |
|---|---|
| pytest domaine admissions, HTTP admissions, matrice complémentaire, migration et schéma PostgreSQL | **14 passed** |
| Ruff sur la nouvelle matrice HTTP | **PASS** |
| oxlint sur AdmissionsPage, test et service admissions | **PASS, aucun avertissement** |
| Vitest sur AdmissionsPage | **3 passed** |
| TypeScript, npx tsc -b | **PASS** |
| PostgreSQL neuf, initialize() | **PASS, version 092** |
| PostgreSQL temporaire, upgrade 091→092 | **PASS** |

Les tests Python gardent deux avertissements provenant de dépendances : dépréciation de opentelemetry._logs dans la télémétrie FastAPI et dépréciation de l’usage de httpx par Starlette TestClient. Ils ne sont pas liés à la logique d’admission.

Les tests ont d’abord révélé deux défauts dans les nouvelles données de test : un libellé d’année trop long et un cas de refus préparé par le helper dans l’état accepté. Ces fixtures ont été corrigées. La passe finale complète est verte.

## 8. Limites restantes

- Aucun E2E navigateur Playwright d’admission n’a été exécuté.
- Aucun essai mobile réel ni audit lecteur d’écran n’a été mené.
- Les erreurs de stockage/chiffrement sont couvertes par les tests ciblés précédents; les pannes réseau et fournisseurs ne font pas partie de ce lot.
- L’expiration reste une opération manuelle lancée par un utilisateur autorisé; aucun travail planifié n’a été ajouté.
- Les tests de l’ensemble du dépôt, Mypy, build frontend de production, charge et sécurité exhaustive n’ont pas été exécutés.
- PostgreSQL a validé le schéma d’installation et d’upgrade, mais pas l’ensemble des cas métier sur ce moteur.

## 9. Fichiers de ce lot et protection du dépôt

Fichiers modifiés ou ajoutés pendant ce lot :

- frontend/src/features/admissions/AdmissionsPage.tsx
- frontend/src/features/admissions/AdmissionsPage.test.tsx
- tests/integration/test_admissions_validation_matrix.py
- docs/audits/implementation/phase-2g-b-validation-complement.md

Les deux fichiers frontend appartenaient déjà au dossier admissions non suivi avant ce lot; ils n’ont pas été remplacés. Le nouveau test et ce rapport sont ajoutés dans le workspace existant. Les autres modifications préexistantes n’ont pas été touchées.

Branche et HEAD inchangés, index Git propre. Aucune base utilisateur n’a été ouverte/modifiée; aucun processus PostgreSQL préexistant n’a été arrêté; aucun commit, push, merge, rebase, reset ou nettoyage du worktree n’a eu lieu.

## Décision du lot B

**PASS WITH CONDITIONS.** Les vérifications HTTP ciblées, la matrice des huit profils, les failpoints de transaction, les contrôles de migration PostgreSQL et la correction des avertissements React demandés dans ce lot sont validés.

Les limites listées ci-dessus restent ouvertes. Aucun lot C ou autre lot n’a été commencé. Attendre une nouvelle instruction avant de poursuivre.

