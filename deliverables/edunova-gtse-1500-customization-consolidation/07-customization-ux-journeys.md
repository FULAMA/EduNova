# Parcours UX de personnalisation

## Niveau 1 — mode simple (personne qui travaille chaque jour)

**Parcours :** ouvrir sa tâche dans Élèves, Présences, Notes, Finance ou RH → traiter les dossiers autorisés → voir confirmation ou erreur compréhensible.

**Actions permises :** lecture et mutations métier que le rôle accorde; filtres temporaires; correction par action dédiée.

**Ne pas montrer :** versions de schéma, opérateurs, configuration d'autres domaines, expressions, switches de sécurité.

**Prévenir :** confirmation fausse avant commit, boutons morts, données inter-tenant et saisie qui écrase un résultat déjà émis. Preuve : tâche réelle chronométrée sur desktop/mobile, erreurs récupérables et accessibility check.

## Niveau 2 — mode configuration (admin école guidé)

**Parcours année scolaire :** Mise en service → assistant : année/date → structure/options/classes → périodes/matières → prévisualiser dépendances → enregistrer brouillons → activer selon permission.

**Parcours policy :** choisir policy/portée/année → modifier valeurs autorisées → aperçu avant/après → expliquer effets → demander revue → publier → voir numéro et date d'effet.

**Parcours module custom :** décrire besoin → lire l'indication « fiche annexe » → contrôler champs/types/relations → sensibilité et accès → valider limites → enregistrer. Les actions de publication et delete ne doivent pas être simulées.

Une personne qui n'est pas spécialiste numérique doit pouvoir revenir, corriger un brouillon et comprendre quelles données sont touchées sans lire un document technique.

## Niveau 3 — mode avancé (admin expérimenté)

Un écran secondaire expose versions, JSON manifeste non exécutable, compatibilité, dépendances, diff et export audit. Un feature switch ne permet jamais d'activer du SQL/JS/HTML arbitraire ni de lever une règle d'autorisation. Publication d'un élément critique requiert les rôles ratifiés; chaque erreur de compatibilité donne cause et action.

## Mécanismes UX recommandés

- Progressive disclosure et langage école; pas un menu géant de réglages.
- Brouillon sauvegardé et récupérable; indication claire « pas encore publié ».
- Résumé d'impact avant confirmation, nombre d'élèves/frais concernés avec source et moment du calcul.
- Les actions irréversibles métier renvoient à correction compensatoire.
- Clavier, contraste, lecteur d'écran, petits téléphones Android et réseau lent testés séparément.

## Preuves requises

Parcours d'observation avec direction, secrétariat, enseignant, finance, utilisateur ordinaire et admin avancé. Pour chaque tâche : réussite sans aide, temps médian, erreurs, reprises, compréhension de l'impact, taille d'écran, connexion. Aucun score UX ne vient de la seule inspection du TSX.

## État actuel

L'existence d'écrans spécialisés et d'assistants est vérifiable dans frontend/src/features/setup et frontend/src/features/custom-modules. Les scénarios ci-dessus sont des propositions; l'UX en production n'est pas observée et reste non validée.
