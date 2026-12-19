# Lot 17 — Habilitations granulaires et délégations contrôlées

Date : 15 décembre 2026  
Migration : `066_permissions_and_delegations`

## Fonctionnalités livrées

- Catalogue centralisé de permissions métier : RH, finances, secrétariat, direction et fonctions pédagogiques.
- Calcul des permissions effectives à partir du rôle canonique, des dérogations et des délégations actives.
- Dérogations explicites ALLOW/DENY avec justification, date de création et expiration facultative.
- Délégations temporaires d'une permission détenue par le délégant.
- Révocation d'une dérogation ou d'une délégation avec audit.
- Consultation des permissions effectives de l'utilisateur courant.
- Gestion administrative des permissions et délégations dans l'interface dédiée.

## Garde-fous

- Les permissions `permissions.manage` et `permissions.delegate` ne peuvent pas être déléguées ni modifiées par dérogation.
- Seul ADMIN peut créer une dérogation ALLOW/DENY.
- ADMIN et DIRECTION peuvent déléguer une permission qu'ils détiennent par défaut.
- Délégation à soi-même interdite.
- Durée maximale d'une délégation : 30 jours.
- Une dérogation peut durer au maximum 365 jours ; l'interface privilégie une durée courte.
- Seul le délégant ou ADMIN peut révoquer une délégation.
- Les vérifications sont effectuées côté API ; masquer un bouton dans l'interface ne constitue jamais une autorisation.
- Les contrôles restent tenant-scoped et les opérations sont auditées.

## Limites

- Pas de création de rôles arbitraires ni de constructeur de rôles personnalisés.
- Les permissions restent un catalogue versionné dans le code.
- Une matrice de séparation des tâches doit être validée par établissement avant d'ouvrir toutes les dérogations possibles.
- Les dérogations permanentes ne sont pas recommandées pour les accès sensibles.

## Validation

- Tests du dépôt de permissions : rôle par défaut, dérogations, expiration, délégation, révocation, refus d'accès et isolation tenant.
- Migration testée sur base SQLite en mémoire et copie de validation uniquement.

