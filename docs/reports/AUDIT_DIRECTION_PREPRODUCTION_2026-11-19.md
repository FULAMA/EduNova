# Audit strict d'EduNova du point de vue d'une direction d'établissement

**Date :** 19 novembre 2026  
**Nature :** revue du dépôt et des parcours/capacités déclarés dans le code. Ce n'est ni un audit de sécurité indépendant, ni une recette visuelle dans un navigateur, ni une preuve de disponibilité en production.

## Verdict exécutif

**NO-GO pour une production avec des données réelles d'élèves aujourd'hui.**  
**GO conditionnel pour poursuivre un MVP en préproduction isolée**, avec données fictives et utilisateurs pilotes.

EduNova a une architecture de domaine structurée, plusieurs opérations scolaires utiles, une vraie séparation tenant/RBAC côté serveur, une chaîne CI backend et un PWA qui met en cache les fichiers statiques sans mettre en cache les réponses API protégées. Cela donne une base crédible pour continuer. Mais une direction ne peut pas encore opérer l'établissement de bout en bout : l'entrée des utilisateurs élèves/parents dans leur espace est incomplète, les interfaces enseignants restent en lecture seule, la chaîne CI ne contrôle pas le frontend/mobile, et l'exploitation de la base et des sauvegardes n'est pas démontrée.

## Appréciation stricte

| Dimension | Note de préparation | Verdict de direction |
| --- | ---: | --- |
| Utilisation quotidienne | 4/10 | Utile pour certains dossiers, classes, présences et opérations financières ; pas encore l'ERP opérationnel complet de l'établissement. |
| Fiabilité et exploitation | 3/10 | Le CI backend existe ; livraison, restauration, observabilité, concurrence de base et validation des clients ne sont pas démontrées. |
| Sécurité | 5/10 | Bons contrôles d'identité et de portée, mais des blocages subsistent pour le web, le mobile et le cycle de vie des comptes. |
| Cohérence visuelle/UX | 5/10 | Tokens et composants communs amorcés ; portails partiellement harmonisés, incohérences de textes et palettes restantes ; aucun contrôle visuel de bout en bout joint à cette revue. |
| Prêt pour production | **NON** | Pilote avec données réelles refusé jusqu'à fermeture des bloqueurs P0 et exercice de restauration. |

Ces notes sont des évaluations de préparation produit, pas des métriques de qualité calculées.

## Ce qui est déjà utile

- Le code sépare les domaines Identité, Scolarité, Finance et Tenancy, avec cas d'usage et ports/adaptateurs.
- Dossiers élèves, classes, années/affectations, consultation de résultats, bulletins, présences et finance ont des routes et des écrans.
- Des règles importantes existent : tenant dans les requêtes, contrôles de rôle côté serveur, corrections versionnées/append-only dans les flux académiques et financiers, paiements USD/CDF non additionnés, contexte élève dérivé du compte connecté.
- L'authentification inclut mot de passe haché, JWT, sélection de tenant, 2FA, révocation/anti-rejeu de certains jetons et liaison Google par identifiant stable. Les tests d'intégration couvrent plusieurs frontières de tenant.
- Le service worker sert le shell/fichiers statiques hors réseau ; son code laisse les requêtes API et opérations non-GET sur le réseau. Il ne prétend donc pas confirmer une opération métier hors ligne.
- La chaîne CI vérifie actuellement le backend (compilation, Mypy, Ruff, Bandit et pytest). C'est une base ; `pip-audit` y est explicitement non bloquant.

## Bloqueurs P0 — à fermer avant le pilote réel

### P0.1 — Aucun onboarding élève complet

La route publique `/auth/register` crée un utilisateur `STUDENT`, mais pas son membership établissement ni son lien à une fiche élève. Le `POST /student-links` est réservé à `ADMIN` et exige déjà un utilisateur actif avec membership `STUDENT`. Le dépôt ne montre pas d'écran d'administration pour créer/provisionner le compte, créer son membership et faire le lien. Un élève ne peut donc pas entrer dans son dossier par un parcours produit complet et supportable.

**Décision requise :** invitation contrôlée par l'établissement, qui reçoit le secret initial, élève mineur, canal vérifié, durée/usage unique, récupération et révocation. Ne pas faire de liaison automatique par e-mail.

### P0.2 — Pas de parcours admin complet pour les relations et comptes

Les API de rattachement parent-enfant et compte-élève ne constituent pas encore un workflow opérable par le personnel. La relation parent active ouvre un accès sensible aux bulletins ; l'administration doit pouvoir vérifier, consulter, corriger et révoquer avec audit et procédure de recours. Les preuves, la rétention et la révocation du lien parent-enfant sont encore ouvertes dans le registre.

### P0.3 — Pas de preuve de reprise après perte/corruption

Le runtime cible est configuré autour d'un fichier SQLite unique (`EDUNOVA_DATABASE_PATH`, `edunova.db` par défaut). Aucun processus de sauvegarde, chiffrement, restauration testée, RPO/RTO ou procédure d'incident n'a été trouvé dans les artefacts examinés. Un fichier copié manuellement n'est pas une stratégie de reprise SaaS.

**Décision technique :** SQLite peut être acceptable pour un pilote mono-instance à faible volume avec sauvegardes cohérentes vérifiées ; le SaaS multi-instance/concurrent doit avoir un moteur et un plan d'exploitation validés, généralement PostgreSQL géré.

### P0.4 — Matrice de sécurité web à resserrer et compléter

- Le middleware CORS accepte toujours une regex `http://127.0.0.1:<port>` indépendamment de l'environnement. Cette exception de développement ne devrait pas s'appliquer à production.
- Les tokens sont dans `sessionStorage`, donc lisibles par tout script exécuté dans l'origine en cas de XSS. La page `index.html` et le middleware observés n'émettent pas de Content-Security-Policy.
- L'API en production ajoute HSTS, `nosniff`, `X-Frame-Options`, Referrer-Policy et Permissions-Policy : bons contrôles, mais insuffisants pour lever les deux points ci-dessus.
- Le limiteur est en mémoire par processus ; avec plusieurs workers/instances, les limites ne sont pas partagées et redémarrent avec le processus.

**À produire :** modèle de menace, origines CORS exactes de production, CSP testée avec Google/ressources nécessaires, politique de session et limites distribuées, plus tests négatifs tenant/role et revue sécurité externe avant ouverture.

### P0.5 — Le mobile Flutter est un prototype, pas un client publiable

La session utilise `MemorySessionStore` et le commentaire du code dit explicitement de remplacer cet adaptateur avant production. L'URL par défaut est HTTP sur `10.0.2.2:8017` (émulateur Android). Le client n'implémente pas de renouvellement de session dans `ApiClient`. Aucun build/signature/publication mobile ni pipeline Flutter n'est établi.

### P0.6 — Chaîne CI ne protège pas tout le produit

Le workflow CI ne lance ni `npm ci`, ni tests/build/lint frontend, ni analyse/tests Flutter. `pip-audit` est en `continue-on-error`. La dernière exécution complète de la CI et le statut actuel du workflow n'ont pas été vérifiés dans cette revue. Tant que la CI ne bloque pas sur les clients réellement publiés et les dépendances vulnérables, un merge vert ne garantit pas un produit intégrable.

### P0.7 — Les changements de schéma ne sont pas opérés comme une livraison

`ApplicationContainer` initialise la base au démarrage et lance le runner des migrations. Le runner regroupe les migrations dans un savepoint, ce qui est positif, mais aucun job d'exploitation séparé, préflight, backup préalable, approbation de migration, compatibilité de déploiement ou rollback documenté n'a été repéré. La migration au démarrage de chaque instance est un risque de déploiement et de concurrence à traiter avant une production multi-instance.

## Écarts métier qui limitent la couverture scolaire

| Besoin d'un établissement | Situation observée | Verdict |
| --- | --- | --- |
| Élèves et dossiers | Répertoire, détails, détection de doublons par avertissement et données académiques | Bon socle, mais cycle d'admission, historique administratif complet et compte utilisateur restent à fermer. |
| Années/classes/affectations | Années et affectations existent ; la configuration de périodes reste limitée selon les décisions | Utilisable par morceaux ; calendrier officiel et transitions doivent être éprouvés dans un cas pilote. |
| Présences | Écran de saisie et API existent, actuellement réservés à l'administration | Ne couvre pas le pointage enseignant rapide ni un flux de justification complet. Pas d'activation enseignant sans décision métier. |
| Notes et bulletins | Résultats, délibération et bulletins versionnés existent ; portails consultent les données publiées | Il faut démontrer le cycle complet enseignant → vérification → délibération → publication → correction, avec données réalistes. |
| Parents | Portail limité aux bulletins officiels d'enfants liés ; pas de finance/présences | Règle claire, mais création/vérification/révocation des liens doit être exploitable et auditée. |
| Professeurs | Portail de consultation des affectations | Les enseignants ne peuvent pas accomplir les tâches pédagogiques quotidiennes via ce portail. |
| Finance | Frais, paiements, reçus, contre-écriture, arriérés ; relance actuelle = trace d'un contact manuel | Bon socle de caisse/contrôle, mais rapprochement bancaire, grand livre/comptabilité, clôtures, exports et rapports de trésorerie ne sont pas démontrés. |
| Communication | Décision de confidentialité existe, mais aucun centre d'envoi/delivery testé dans le workflow principal | Pas de notification à considérer comme envoyée ou livrée actuellement. |
| Services d'établissement | Pas de parcours opérationnel observé pour emploi du temps, RH/personnel, paie, transport, bibliothèque, inventaire ou admission complète | EduNova n'est pas encore un ERP scolaire complet. Définir le périmètre commercial du MVP explicitement. |

## UX et cohérence visuelle

- Le web possède des tokens partagés et l'évolution récente ajoute un `PageHeader` pour quelques écrans. Cela améliore la cohérence mais ne prouve pas que tous les modules ont la même hiérarchie, densité, accessibilité clavier, états vides et comportement mobile.
- Les portails élève, parent et enseignant viennent d'être rapprochés visuellement, mais aucune capture ni recette navigateur multi-rôle n'a été produite pour cet audit.
- Les couleurs de marque divergent entre tokens web (`#123B4A`), manifeste PWA (`#0d4f4a`) et thème Flutter (`#0b5d4b`).
- Plusieurs textes français apparaissent doublement encodés dans le code (ex. libellés de navigation/écrans contenant `Ã` ou `â`). Cela peut sortir tel quel dans l'interface et doit faire l'objet d'une correction d'encodage suivie d'une recette visuelle.
- L'écran élève affiche maintenant un libellé explicite si matière/période est indisponible au lieu d'exposer l'identifiant interne. Cette convention doit être appliquée à tous les écrans.

## Ordre strict de construction

### Étape 0 — Geler le périmètre du pilote et les décisions

Établissement pilote, un calendrier officiel, rôles actifs, données importées, bulletins que l'on considère officiels, règles de compte mineur/responsable, traitement des absences et accès de l'enseignant. Maintenir les décisions existantes : pas de présence/finance parent, pas de saisie professeur tant qu'elle n'est pas ratifiée.

**Sortie :** matrice rôles × commandes × champs ; scénarios acceptation écrits ; aucune règle contradictoire dans les documents canoniques.

### Étape 1 — Finir identité et accès personnel/famille

Flux admin d'invitation/provisioning, membership tenant, activation à usage unique, liaison élève, liaison parent vérifiée, suspension/révocation, récupération de compte et journal des actions. Fermer les décisions de preuve et de rétention avant de conserver des documents personnels.

**Sortie :** un nouvel élève et un responsable de test accèdent au bon dossier ; aucun compte ne voit un autre tenant/dossier ; l'établissement peut retirer proprement l'accès.

### Étape 2 — Fermer un cycle scolaire complet

Éprouver classe/année/affectation, saisir l'appel professeur si décidé, saisir notes/absences d'évaluation si décidé, gérer contestation/correction, délibérer, émettre le bulletin et le consulter sur les portails. Fournir imports/exports contrôlés pour ne pas imposer une double saisie à l'établissement.

**Sortie :** une classe pilote passe un trimestre fictif complet, avec historique auditable et contrôles des notes manquantes/absences/zéros.

### Étape 3 — Fermer les comptes financiers mensuels

Faire évoluer du paiement individuel vers journal filtrable, clôture de caisse, export rapprochable, contrôle des contre-écritures et état des soldes, sans fusionner USD/CDF. Garder la relance manuelle explicitement distincte de l'envoi.

**Sortie :** totaux de caisse réconciliés sur jeu de données pilote et reçus récupérables après sauvegarde/restauration.

### Étape 4 — Durcir et rendre opérable la plateforme

Choisir hébergement/domaine/TLS/base, isoler exécution des migrations, provisionner les secrets, fixer CORS/CSP/session, limiteurs partagés, sauvegarde chiffrée/restauration, logs sans données sensibles, métriques/alertes, runbook d'incident et procédure de retour arrière.

**Sortie :** staging identique à la topologie cible, reprise prouvée, vulnérabilités traitées, tenant isolation testée et responsable d'astreinte nommé.

### Étape 5 — Recette et ouverture graduelle

CI bloque sur backend + frontend + client mobile retenu ; tests navigateur réels pour chaque rôle ; tests petit écran, clavier, contraste, session expirée, coupure réseau, doublons de formulaire, permissions refusées et deux tenants. Former personnel et traiter les retours d'un groupe pilote avant import de données réelles.

**Sortie :** critères de recette signés par direction, responsable métier et responsable technique ; décision go/no-go documentée.

## Conditions minimales de GO

Pas d'ouverture aux données réelles tant que les sept P0 ne sont pas fermés ou explicitement acceptés par un responsable habilité, que le cycle élève/compte/portail n'est pas reproductible, qu'une restauration n'a pas été réussie, que les contrôles d'accès cross-tenant ne sont pas prouvés et que chaque rôle pilote n'a pas passé sa recette navigateur.
