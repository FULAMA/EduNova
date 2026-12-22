# Suivi d’audit sécurité et usage quotidien — 21 décembre 2026

## Décision de l’audit

L’application possède des contrôles d’accès cohérents entre JWT, appartenance active au tenant et rôle métier. Le schéma et neuf parcours métier ont maintenant été exécutés sur un vrai PostgreSQL local isolé, en plus des tests SQLite. Cela confirme la compatibilité des parcours testés, mais ne constitue pas une recette de production : la mise à niveau d’une ancienne base PostgreSQL, la charge distribuée, la sauvegarde/restauration et les essais avec un compte de client restent à faire. Garder le lancement général bloqué jusqu’aux vérifications de mise en service listées plus bas.

Le suivi ferme trois lacunes visibles dans l’audit fonctionnel précédent : l’appel enseignant depuis son portail, la consultation des présences depuis le portail parent et la gestion des annonces depuis une interface. Il ferme aussi une fuite de données salariales par le rôle Caissier.

## Changements réalisés

### Paie et confidentialité

- Le rôle **Caissier** ne peut plus lire les employés, les périodes de paie, le rapport PDF ni les fiches de paie. Ces routes exigent désormais un rôle `ADMIN`, `DIRECTION` ou `ACCOUNTANT`.
- L’écran Finances masque l’entrée « Paie du personnel » au Caissier, tout en conservant son encaissement des frais scolaires.
- Un test HTTP vérifie les réponses 403 du Caissier sur les quatre formes de lecture et l’accès autorisé du Comptable.

### Présence dans les portails

- Le portail enseignant affiche « Faire l’appel » pour ses classes affectées : période et date, roster de la classe, statut présent/absent/en retard, justification, vérification avant enregistrement et reprise après erreur.
- Un relevé déjà enregistré est verrouillé depuis le portail enseignant; la correction passe par la Direction afin de conserver la traçabilité.
- Le parent lié à un élève peut choisir une période et consulter les absences, retards et jours présents. Les périodes brouillon sont cachées; le contrôle du lien parent/enfant est refait côté API pour chaque appel.

### Annonces

- L’administration et la Direction disposent d’un écran pour rédiger un brouillon, sélectionner l’audience, publier dans les portails puis archiver.
- Les annonces visibles selon l’audience active sont maintenant affichées dans les portails parent, enseignant et élève; le filtrage de public reste fait par l’API avec le rôle actif du tenant.
- L’écran indique qu’une publication dans EduNova **n’envoie pas** automatiquement de SMS ou d’e-mail. Aucun envoi externe n’est promis par cette interface.

### Cohérence des tests

- Les tests de promotion, de résumé élève et de profil d’établissement ont été alignés sur les contrats actuels sans affaiblir la vérification d’isolation tenant.
- Le scénario de profil construit maintenant le schéma de branding attendu par le dépôt testé.

## Résultats sécurité vérifiés

- Le scan OpenAPI local recense **300 opérations** : **289 avec authentification Bearer** et 11 opérations sans Bearer.
- Les 11 opérations publiques sont : santé de l’API, inscription, connexion, sélection de tenant, nonce et connexion Google, renouvellement et déconnexion, connexion 2FA, et catalogue public des permissions. Le catalogue expose des noms de capacités, pas des données d’établissement.
- Les routes métier tenant-scopées vues dans le scan contrôlent l’utilisateur, son tenant actif et le rôle requis; les parcours parent contrôlent en plus l’association parent/élève.
- Les réponses d’erreur serveur ne renvoient pas le détail de l’exception au client. Les en-têtes de sécurité comprennent anti-sniff, anti-frame, politique de référent et `no-store` hors HTML; HSTS est ajouté en production.
- Les rapports financiers sont tenant-scopés et ne sont plus accessibles aux Caissiers.

## Risques à traiter avant une mise en service générale

| Priorité | Risque restant | Critère avant clôture |
|---|---|---|
| Immédiate | Une clé Groq a été collée dans la conversation avant cet audit. Elle doit être considérée comme compromise. | Révoquer cette clé chez Groq, en créer une nouvelle, vérifier l’activité récente et remplacer la valeur dans la configuration locale/secrets. Ne pas la recopier dans le chat ni dans Git. Aucun motif de clé Groq n’a été trouvé dans les fichiers suivis du dépôt; les variables d’environnement externes n’ont pas été inspectées. |
| Bloquant | La migration d’une ancienne version de schéma PostgreSQL, la charge distribuée et la reprise après sauvegarde ne sont pas validées. | CI PostgreSQL éphémère; migration d’une version précédente avec contrôle d’intégrité; essais de charge et de restauration. |
| Haute | Le rate limiter de connexion est en mémoire et propre à un processus. Plusieurs workers peuvent chacun appliquer leur propre quota. | Remplacer par une réserve partagée, par exemple Redis, avant de déployer plusieurs workers ou plusieurs instances. |
| Haute | Les jetons de session sont conservés dans `sessionStorage`, donc accessibles à du JavaScript exécuté sur le domaine. Les en-têtes CSP de l’API ne protègent pas le HTML servi par l’hébergeur frontend. | Définir et vérifier une CSP stricte sur l’hébergeur frontend, auditer les dépendances/scripts tiers et réévaluer le stockage des jetons avant une exposition publique. |
| Haute | Les informations de santé et de famille des élèves sont sensibles. La conservation, l’export et la suppression n’ont pas été validés par l’école. | Définir les personnes habilitées, la durée, le motif, la suppression et les règles d’export avant d’activer ces champs en production. |
| Moyenne | La migration depuis un ancien logiciel ne sait pas encore faire correspondre des colonnes inconnues aux champs personnalisés. L’import standard reste centré sur les élèves. | Compléter la passerelle guidée pour responsables, classes, inscriptions et soldes avec aperçu, rapprochement et reprise idempotente. |
| Moyenne | Les annonces publiées sont visibles dans les portails; aucune preuve d’envoi SMS/e-mail ou de suivi de lecture n’est ajoutée. | Si l’école le demande, intégrer un fournisseur de notification et journaliser livraison/échec séparément de la publication. |
| Moyenne | La suite navigateur couvre le parcours d’administration principal, mais pas encore chaque scénario enseignant, parent et élève. | Ajouter des parcours par rôle sur une base jetable avant une recette client; les contrats HTTP par rôle sont déjà testés. |

## Vérifications locales

| Contrôle | Résultat |
|---|---:|
| Tests frontend Vitest | 350 réussis, 75 fichiers |
| Build et vérification TypeScript | Réussis |
| Lint frontend | Code de sortie 0; avertissements React non bloquants sur quelques effets de chargement et l’actualisation rapide |
| E2E navigateur avec mutations activées | 12/12 réussis : inscription/connexion, affichage mobile et parcours élève → champs familiaux → frais → deux versements jusqu’à « En ordre » |
| Tests backend ciblés après corrections | 13 réussis sur contrats, isolation tenant, paie et portail parent; un second contrôle sécurité ciblé : 6 réussis |
| Suite backend complète | 1 971 réussis, 0 échec; 2 avertissements de dépréciation FastAPI/Starlette |
| PostgreSQL réel isolé | 9/9 parcours réussis : inscription, année scolaire, isolation tenant, frais et PDF, paie et paiements partiels, droits Caissier/Comptable, présences parent et ciblage des annonces |
| PostgreSQL, migration historique, charge et reprise | Migration d’une ancienne version, charge et sauvegarde/restauration non exécutées |

Les neuf scénarios PostgreSQL ciblés et les scénarios navigateur mutateurs ont utilisé des bases temporaires fraîches, supprimées ensuite; aucune base de test temporaire ne reste sur le serveur. Les tests HTTP SQLite utilisent une base locale en mémoire. Aucun tenant de production ni aucune donnée client n’ont été modifiés.

### Couverture métier

- **Identité et tenants :** inscription d’établissement, connexion, sélection de tenant, sessions, rôles, autorisations et séparation des données.
- **Scolarité :** années et périodes, classes et structures, inscriptions/transferts, évaluations, délibérations, bulletins, présences, risque scolaire et horaires.
- **Élèves et responsables :** création, modification, matricule, import, informations personnelles/familiales, liens parent-enfant, portails, demandes et documents officiels.
- **Finances et RH :** frais, affectation à une classe, versements partiels/complets, reçus PDF, annulation/idempotence, rapports, paie nette saisie par période et droits Caissier/Comptable.
- **Vie de l’établissement :** annonces, secrétariat, support, modules personnalisés, tableau de bord et contrôle de plateforme.
- **Intelligence artificielle et services externes :** contrats API et replis testés localement; les fournisseurs IA, SMS, e-mail et paiement n’ont pas été appelés en direct.

Le navigateur vérifie le parcours d’administration principal. Les scénarios des autres rôles sont vérifiés au niveau HTTP/intégration; une recette navigateur distincte pour chaque rôle reste utile avant une mise en service générale.

## Parcours quotidien le plus simple retenu

- **Direction / Administration :** chercher « Annonces » dans la navigation; rédiger, choisir une audience et enregistrer; publier seulement après relecture.
- **Enseignant :** ouvrir « Espace enseignant » pour lire les annonces; choisir la classe, vérifier la date et l’appel, puis confirmer une seule fois.
- **Parent :** ouvrir « Espace parent » pour les annonces; sélectionner l’enfant et choisir la période pour les présences.
- **Élève :** ouvrir « Espace élève » pour les annonces destinées aux élèves et l’ensemble de l’établissement.
- **Caissier :** ouvrir « Finances » et encaisser un versement; aucun salaire ni écran de paie ne lui est proposé.
