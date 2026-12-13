# EduNova — Registre des 50 décisions architecturales

> **Statut :** 50 décisions validées sur 50  
> **Date de clôture :** 4 décembre 2026  
> **Dépôt :** `FULAMA/EduNova`  
> **Branche documentaire :** `docs/architecture-decisions-50`  
> **Nature du document :** référentiel de décisions produit, métier et architecture. Ce registre ne constitue pas une preuve que toutes les capacités décrites sont déjà implémentées.

## 1. Objet et règles de gouvernance

Ce document consolide les 50 décisions validées pour guider la conception, la stabilisation et l'évolution d'EduNova, ERP scolaire SaaS destiné notamment aux établissements de la République démocratique du Congo.

Les décisions définissent une **architecture cible**. Elles doivent être confrontées à l'état réel du dépôt avant toute implémentation. Elles n'autorisent pas une réécriture générale, une migration technique automatique, ni l'ajout immédiat de tous les composants envisagés.

Principes directeurs :

- préserver le monolithe modulaire et renforcer ses frontières avant d'envisager une extraction de services ;
- privilégier les contrats publics, les dépendances contrôlées et la propriété des données par domaine ;
- protéger les données de chaque établissement et appliquer les permissions au niveau des opérations ;
- garantir la cohérence des opérations académiques et financières ;
- mesurer avant d'optimiser et introduire la complexité uniquement lorsqu'un besoin démontré la justifie ;
- rendre les traitements asynchrones, les événements, les migrations et les intégrations observables et récupérables ;
- livrer progressivement avec des tests et des mécanismes de retour arrière ou de correction adaptés ;
- documenter les décisions et maintenir la compatibilité des contrats dans le temps.

## 2. Registre synthétique des décisions

| N° | Domaine | Choix validé |
|---:|---|---|
| 01 | Architecture globale | **B — Monolithe modulaire** |
| 02 | Périmètre fonctionnel | **B — ERP scolaire intégré et extensible** |
| 03 | Organisation des établissements et années scolaires | **B — Structure hiérarchique et cycles académiques explicites** |
| 04 | Rôles et responsabilités | **C — RBAC + ABAC hybride** |
| 05 | Orchestration des processus métier | **C — Événementiel + orchestration sélective** |
| 06 | Organisation des modules métier | **C — Domaines métier + Clean Architecture interne, proportionnelle à la complexité** |
| 07 | Accès intermodules aux données | **C — Contrats publics, ports et adaptateurs** |
| 08 | Gestion des événements | **C — Outbox transactionnelle + bus interne durable** |
| 09 | Contrats publics entre modules | **C — Contrats publics versionnés et gouvernés** |
| 10 | Erreurs et transactions | **C — Transactions locales, erreurs typées et compensations sélectives** |
| 11 | Tâches asynchrones | **C — Traitement asynchrone durable et orchestré progressivement** |
| 12 | Évolutivité et extensibilité | **B — Points d'extension contrôlés** |
| 13 | Authentification et sessions | **C — Authentification hybride avec gestion centralisée des sessions** |
| 14 | Implémentation des autorisations | **C — Moteur central de politiques RBAC + ABAC** |
| 15 | Isolation multi-tenant | **C — Isolation hybride : base partagée par défaut, base dédiée si nécessaire** |
| 16 | Utilisateurs et invitations | **C — Identité globale, invitations sécurisées et cycle de vie avancé** |
| 17 | Relations parents-enfants | **C — Relations contextualisées avec responsabilités et permissions distinctes** |
| 18 | Traçabilité et audit | **C — Audit métier structuré et protégé** |
| 19 | Protection des données sensibles | **C — Gouvernance complète du cycle de vie des données** |
| 20 | Inscriptions et réinscriptions | **C — Cycle complet et configurable** |
| 21 | Dossiers scolaires | **C — Dossier longitudinal et gouverné** |
| 22 | Classes et promotions | **C — Gestion complète et configurable des parcours** |
| 23 | Enseignants et affectations | **C — Gestion complète des ressources pédagogiques** |
| 24 | Matières et programmes | **C — Référentiel pédagogique versionné et configurable** |
| 25 | Notes et évaluations | **C — Système complet de gestion des évaluations** |
| 26 | Bulletins et délibérations | **C — Système complet de certification et de délibération** |
| 27 | Calendriers, présences et absences | **C — Gestion intelligente et complète de la vie scolaire** |
| 28 | Configuration des frais scolaires | **C — Référentiel financier réglementé et versionné** |
| 29 | Applicabilité des frais | **C — Moteur de règles déterministe de détermination des frais** |
| 30 | Facturation et échéanciers | **C — Plateforme complète de facturation et de gestion des créances** |
| 31 | Paiements, remboursements et soldes | **C — Plateforme intégrée de gestion des paiements** |
| 32 | Comptabilité, devises et rapprochements | **C — Moteur comptable intégré et configurable** |
| 33 | Dépenses et budgets | **C — Plateforme intégrée de gestion financière et budgétaire** |
| 34 | Notifications multicanales | **C — Plateforme centrale de communication événementielle** |
| 35 | Messagerie | **C — Plateforme complète de messagerie et collaboration contextuelle** |
| 36 | Portails parents et élèves | **C — Écosystème complet de portails familiaux et pédagogiques** |
| 37 | IA pédagogique | **C — Plateforme complète d'intelligence pédagogique gouvernée** |
| 38 | Automatisation métier | **C — Plateforme complète d'orchestration et d'automatisation autonome gouvernée** |
| 39 | Modèle de données et intégrité | **C — Plateforme complète de gouvernance et d'intégrité des données** |
| 40 | Migrations | **C — Plateforme complète de gouvernance des migrations** |
| 41 | API et contrats d'intégration | **C — Plateforme complète d'API et d'intégration gouvernée** |
| 42 | Offline et synchronisation | **C — Plateforme complète Offline-First avec synchronisation gouvernée** |
| 43 | Intégrations externes | **C — Plateforme complète d'intégrations gouvernée et extensible** |
| 44 | Stratégie de tests | **C — Plateforme complète de qualité et de tests gouvernés** |
| 45 | Qualité statique et standards | **C — Gouvernance complète de la qualité logicielle** |
| 46 | Sauvegardes et restauration | **C — Plateforme complète de sauvegarde, continuité et reprise après sinistre** |
| 47 | Journalisation et observabilité | **C — Plateforme complète d'observabilité gouvernée** |
| 48 | Déploiement et CI/CD | **C — Plateforme complète de livraison et de gouvernance CI/CD** |
| 49 | Performance et scalabilité | **C — Plateforme complète de performance et de scalabilité gouvernée** |
| 50 | Versions et évolutions futures | **C — Plateforme complète de gouvernance des versions et des évolutions** |

## 3. Portée et implications des décisions

### 3.1 Architecture, modularité et collaboration (01–12)

- Le système reste un **monolithe modulaire**. Les modules sont organisés par domaines métier et possèdent des responsabilités clairement délimitées.
- L'ERP couvre les domaines scolaires, administratifs, financiers, humains, communicationnels et pédagogiques, avec des extensions gouvernées.
- Les établissements, leurs structures, cycles et années scolaires sont représentés explicitement.
- Les autorisations combinent RBAC (rôles) et ABAC (attributs et contexte).
- Les processus utilisent des événements métier et une orchestration sélective : un événement ne remplace pas une commande synchrone lorsqu'une réponse immédiate est nécessaire.
- Chaque domaine adopte une Clean Architecture interne proportionnée à sa complexité.
- Les échanges intermodules passent par des contrats publics, ports et adaptateurs ; un module ne manipule pas directement les tables privées d'un autre.
- La publication fiable des événements s'appuie sur une outbox transactionnelle et un mécanisme interne durable.
- Les contrats sont versionnés, documentés et testés.
- Les transactions restent locales à leur frontière de cohérence ; les erreurs sont typées et les compensations sont réservées aux processus qui le nécessitent.
- Les tâches asynchrones sont durables, idempotentes, reprenables et surveillées.
- Les points d'extension sont contrôlés : éviter les abstractions et plugins prématurés.

### 3.2 Identité, sécurité et gouvernance des accès (13–19)

- L'authentification est hybride et les sessions sont gérées de manière centralisée.
- Un moteur de politiques applique les règles RBAC + ABAC de façon cohérente.
- L'isolation des tenants est hybride : base partagée par défaut, base dédiée lorsque les exigences, le volume ou le risque le justifient.
- L'identité globale des utilisateurs est distincte de leurs appartenances, invitations et responsabilités dans chaque établissement.
- Les relations parent-enfant sont contextualisées ; être parent, tuteur ou responsable ne confère pas automatiquement tous les droits.
- L'audit métier est structuré, protégé et distinct des logs techniques.
- Les données sensibles suivent une gouvernance de cycle de vie : collecte minimale, accès justifié, conservation, export, archivage et suppression selon les règles applicables.

### 3.3 Domaines métier scolaires et financiers (20–33)

- Les inscriptions et réinscriptions couvrent le cycle complet, avec validation et historique.
- Le dossier scolaire est longitudinal et gouverné.
- Les classes, promotions et parcours sont configurables et historisés.
- Les enseignants, affectations, matières et programmes sont gérés par des référentiels explicites et versionnés.
- Les évaluations, notes, bulletins et délibérations disposent de règles cohérentes, traçables et contrôlées.
- Les calendriers, présences et absences sont intégrés à la vie scolaire.
- Les frais scolaires sont définis dans un référentiel versionné ; leur applicabilité est déterminée par un moteur de règles explicite.
- La facturation et les échéanciers gèrent les créances sans confondre facture, paiement et solde.
- Les paiements, remboursements et soldes suivent des opérations traçables et idempotentes.
- La comptabilité prend en compte les devises, écritures et rapprochements selon des règles configurables.
- Les dépenses et budgets sont intégrés à la gouvernance financière.

### 3.4 Communication, portails, IA et automatisation (34–38)

- Les notifications sont centralisées, événementielles et multicanales, avec suivi des livraisons et reprises.
- La messagerie fournit une collaboration contextualisée, soumise aux permissions et à l'audit appropriés.
- Les portails parents et élèves exposent uniquement les informations autorisées et utiles à chaque profil.
- L'IA pédagogique est gouvernée : confidentialité, contrôle des accès, traçabilité, évaluation des sorties et supervision humaine pour les décisions sensibles.
- Les automatisations sont orchestrées, observables et gouvernées par des permissions, limites, conditions d'arrêt et mécanismes de reprise. L'autonomie ne signifie pas une exécution sans contrôle.

### 3.5 Données, migrations, API, offline et intégrations (39–43)

- Le modèle de données applique des invariants explicites, contraintes d'intégrité et responsabilités de propriété par domaine.
- Les migrations sont versionnées, reproductibles, contrôlées et testées sur des bases isolées.
- Les API et contrats d'intégration ont des règles de versionnement, d'authentification, d'autorisation, de limitation et de dépréciation.
- Le mode Offline-First prévoit une synchronisation gouvernée : identifiants stables, idempotence, résolution des conflits, reprise et validation côté serveur.
- Les intégrations externes sont isolées derrière des adaptateurs et contrôlées par des politiques de sécurité, quotas, licences et limites de fournisseurs.
- **Exigence pédagogique ajoutée à la décision 43 :** étudier l'intégration de catalogues et API éducatifs donnant accès à des livres, bibliothèques numériques, ressources pédagogiques et espaces d'apprentissage pour les élèves. Distinguer les ressources référencées, consultables et téléchargeables ; vérifier la provenance, les licences, les droits de réutilisation, les restrictions d'âge, les conditions d'accès et les quotas. Une API gratuite ne signifie pas que tous les contenus sont libres de droits. Les enseignants doivent pouvoir recommander des ressources aux élèves ou aux classes avec un contrôle d'accès adapté. Open Library, Google Books et OpenStax ont été cités comme pistes à évaluer, et non comme intégrations déjà approuvées ou garanties.

### 3.6 Qualité, continuité, livraison et évolution (44–50)

- La stratégie de tests couvre les unités, intégrations, contrats, API, parcours E2E critiques, sécurité, multi-tenant, offline, migrations, performance et résilience. La couverture n'est pas maximisée artificiellement.
- La qualité statique est gouvernée : formatage, lint, typage, règles d'architecture, sécurité des dépendances et exceptions documentées. Ne pas masquer les erreurs de typage par des exclusions globales ou des usages injustifiés de `Any`.
- Les sauvegardes sont cohérentes, chiffrées et vérifiées par des exercices de restauration. Les objectifs RPO/RTO doivent être définis. Une sauvegarde n'est fiable que si sa restauration a été testée.
- L'observabilité comprend logs structurés, métriques, traces, alertes, corrélation, suivi des workers, événements, intégrations et synchronisations. Les logs techniques, traces et audits métier restent distincts.
- Le CI/CD suit un flux contrôlé : branche, Pull Request, contrôles automatisés, artefact identifié, recette, approbation, production et surveillance post-déploiement. Les migrations suivent une stratégie compatible, par exemple Expand/Contract ; rollback du code et correction en avant sont choisis selon la compatibilité réelle.
- La performance est pilotée par des mesures et objectifs (latence, débit, erreurs, saturation, retard des workers et événements). Les optimisations, caches, projections, limites par tenant et changements d'infrastructure sont introduits en fonction de mesures et de tests.
- La gouvernance des versions couvre l'application, les modules, API, événements, contrats, migrations, connecteurs et règles métier. Les ADR conservent le contexte, les options, les décisions et leurs conséquences. Les changements incompatibles suivent une politique de dépréciation et de migration ; la dette technique est suivie et priorisée.

## 4. Garde-fous opérationnels du dépôt

Les décisions ne lèvent aucune des protections déjà établies pour le projet :

1. **Ne pas modifier directement `main`** ; passer par une branche de travail et une Pull Request lorsque le workflow du projet l'exige.
2. **Ne pas modifier ni utiliser comme bases de test destructives** les bases permanentes `edunova.db` et `edunova_dev.db`.
3. Ne pas lancer de `reset`, `clean`, `restore`, `checkout`, `pull`, `rebase`, `merge` ou autre opération Git risquant d'écraser du travail existant sans audit et autorisation explicite.
4. Préserver les worktrees, modifications locales, fichiers non suivis et travaux d'agents existants.
5. Avant toute implémentation, vérifier la branche, l'état Git, les changements en cours, les workflows CI, les migrations et les conventions documentaires réelles.
6. Utiliser des bases temporaires ou synthétiques pour les tests et vérifier explicitement leur configuration.
7. Ne pas déduire de ce registre que les outils ou composants cités (Redis, PostgreSQL, OpenTelemetry, Prometheus, Grafana, etc.) sont déjà installés ou qu'ils doivent tous être adoptés.

## 5. Prochaine étape recommandée : audit de conformité architectural

La prochaine étape logique est un **audit opérationnel en lecture seule** du dépôt, suivi d'une matrice de conformité reliant chaque décision à l'existant.

Livrables attendus :

- état réel des branches, worktrees, fichiers modifiés et CI ;
- cartographie des modules et de leurs dépendances ;
- inventaire des contrats, événements, tâches asynchrones et intégrations ;
- cartographie des modèles, migrations et protections des données ;
- état des tests, du typage, du lint et de la sécurité ;
- état des sauvegardes, observabilité, déploiement et performance ;
- écarts classés par criticité, risque, dépendances et effort ;
- feuille de route par phases, sans réécriture globale.

**Aucune implémentation technique n'est lancée par la validation de ce registre.** Chaque correction future devra être planifiée, autorisée et réalisée sur une branche adaptée, en préservant les protections ci-dessus.

## 6. Historique de validation

| Décision | Choix | Commentaire |
|---:|---|---|
| 01–42 | Choix enregistrés dans le registre de conversation | Aucun commentaire complémentaire |
| 43 | C | Ajouter l'étude d'API/catalogues éducatifs gratuits ou accessibles sous licence pour livres, ressources et espaces d'apprentissage des élèves |
| 44–49 | C | Aucun commentaire complémentaire |
| 50 | C | Créer ce document Markdown dans le dépôt EduNova et y consigner les 50 décisions |

---

*Fin du registre architectural — EduNova, 50/50 décisions validées.*
