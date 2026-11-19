# EduNova — Règles métier produit et cohérence visuelle

## Comment lire ce document

- **Validée** : arbitrage présent dans le registre de décisions ; ne pas le modifier silencieusement.
- **En place** : parcours actuellement exposé dans le produit ou contrôlé par le serveur ; à confirmer par test navigateur avant une mise en production.
- **À décider** : proposition de produit, non codable comme règle définitive tant que l’arbitrage indiqué n’est pas rendu.

Ce document synthétise et organise le produit. Le registre [REGISTRE_DECISIONS_METIER_EDUNOVA.md](../decisions/REGISTRE_DECISIONS_METIER_EDUNOVA.md) reste la source de vérité des décisions ratifiées.

> **Écart documentaire à ne pas propager :** certains anciens documents attribuent D24 à la séparation des devises. Dans le registre métier canonique, D19 porte la séparation USD/CDF et D24 les notifications. Pour toute règle contradictoire, le registre canonique prime ; les anciens documents devront être corrigés dans une tranche de documentation dédiée.

## Règles métier par parcours

| Domaine | Règles confirmées | État et garde-fous |
| --- | --- | --- |
| Identité élève | ID interne EduNova ; matricule facultatif ; alerte non bloquante si nom complet normalisé identique dans le même établissement ; toute fusion nécessite une revue humaine. | Validée (D45). Aucun rapprochement ni fusion automatique. |
| Accès et établissements | Les données sont isolées par tenant ; le serveur contrôle le rôle actif, le périmètre et les droits sur chaque commande. Un compte multi-rôles agit dans un contexte actif à la fois. | Validée (D13/D14). Masquer une action dans l’UI ne remplace jamais le contrôle API. |
| Années, périodes et coefficients | Année scolaire, période académique et période d’évaluation sont des notions distinctes. Les modèles officiels et coefficients doivent être vérifiés, adaptés uniquement avec autorisation, versionnés et associés aux calculs concernés. | Validée (D10/D11). Création/édition des périodes reste désactivée selon le périmètre produit courant. |
| Dossiers académiques | Une note absente n’est pas un zéro. Les résultats provisoires sont identifiés ; une correction d’un dossier validé crée une version avec auteur, horodatage et motif ; aucun recalcul historique silencieux. | Validée (D1–D9). Les seuils et formules réels sont configurés par établissement et leurs valeurs pilotes doivent être confirmées. |
| Bulletins | Seuls les bulletins officiellement publiés sont visibles dans les portails autorisés. `ADMIN` et `DIRECTION` peuvent préparer, publier et corriger ; une correction d’un bulletin émis est versionnée. | Validée (PAR-REL-06, BUL-TECH-02). Révocation, accès aux versions remplacées, audit et rétention PDF restent à décider. |
| Relations parent-élève | Cardinalité plusieurs-à-plusieurs, dans le tenant. `ADMIN` ou `DIRECTION` crée un lien actif après vérification par l’établissement. | Validée. Les preuves à garder et la révocation restent à décider ; pas d’accès parent aux présences, résultats détaillés ou finances pour le moment. |
| Espace professeur | Première tranche : lecture des affectations, avec classe, matière et période clairement libellées. | Périmètre produit retenu. Saisie de notes et de présences exclue tant que les règles, validations et responsabilités ne sont pas décidées. |
| Finance | Frais, obligations, paiements confirmés, reçus et arriérés restent dans le tenant. Un paiement confirmé ne s’écrase pas : correction par contre-écriture motivée, tracée et liée au reçu d’origine. USD et CDF ne sont pas convertis automatiquement ; aucune pénalité automatique. | Validée (FIN-ROLE-01, FIN-COR-01, FIN-REC-01, D22/D23). L’interface de relance actuelle consigne un contact déjà fait et n’envoie pas de message. |
| Notifications | Le destinataire doit être autorisé pour l’événement et le tenant ; distinguer tentative, envoi et échec ; ne pas exposer de donnée sensible dans un canal non autorisé. | Validée comme principe (D24). Canaux, préférences, modèles, prestataire, retries et rétention restent à définir avant envoi automatisé. |
| SaaS opérateur | L’administration des plans, abonnements et quotas est séparée du métier scolaire et de sa finance. | Proposition de découpage, pas de règle commerciale ratifiée ; tarifs, période d’essai, suspension, dépassement et facturation SaaS à décider. |

## Parcours UI et état actuel

1. **Journal des paiements — en place** : filtres serveur par période, élève et état de reçu, pagination et reçus téléchargeables ; USD/CDF restent séparés. Le détail de contre-écriture reste dans le dossier financier de l’élève.
2. **Affectations professeur mobile — en place** : consultation seule, libellés académiques résolus et états explicites si une donnée manque ; aucune saisie de notes ou présence.
3. **Bulletins famille mobile — en place** : sélection d’un enfant rattaché et téléchargement des seuls bulletins publiés ; l’API vérifie le tenant et le lien parent actif.
4. **Dossier élève — en place, à étendre** : portail avec affectation, résultats et bulletins ; les prochains travaux portent sur l’historique versionné et une recette multi-rôle complète.
5. **Notifications — à concevoir** : centre d’état et préférences après confirmation des événements/canaux ; aucun envoi implicite depuis un bouton de consignation.
6. **Administration opérateur SaaS — à décider** : organisation et abonnement dans un espace plateforme séparé, après décision du modèle commercial.

Les éléments « en place » nécessitent encore une recette navigateur multi-rôle avant un pilote. Avant d’ouvrir une nouvelle commande métier, définir son acteur, son autorité, son invariant, sa portée tenant, ses transitions, ses traces et son comportement d’échec.

## Accès d’un élève à son espace

### Ce que le système fait actuellement

1. La connexion EduNova authentifie un compte utilisateur et son rôle actif.
2. Le rôle `STUDENT` est autorisé à ouvrir `/app/student-portal`. Après connexion, l’accueil `/app` affiche le portail élève.
3. L’API charge le dossier via `StudentUserLink` dans le tenant actif. Les API vérifient le rôle et déduisent l’élève lié du compte connecté ; l’élève ne choisit pas un `student_id` arbitraire.
4. L’API `POST /student-links` permet à `ADMIN` de rattacher un compte `STUDENT` déjà existant, avec membership actif, à une fiche élève du même tenant. Une fiche déjà associée ou un compte déjà lié est refusé.

**Limite actuelle importante :** la route publique `/auth/register` crée un compte de rôle `STUDENT`, mais le cas d’usage d’inscription ne crée ni membership d’établissement, ni liaison à une fiche élève. Elle ne constitue donc pas un parcours d’inscription autonome complet pour un élève. La route de liaison existe côté API d’administration, mais aucun écran métier de liaison n’a été trouvé, et aucun parcours/API général de création de compte avec membership actif dans un établissement n’a été identifié. Sans compte provisionné, membership actif et liaison de fiche, l’élève ne peut pas ouvrir son dossier ; le portail affiche un message d’indisponibilité/absence de lien. Le provisioning complet est donc un blocage produit à traiter avant le pilote élève ; ne pas demander au personnel de contourner ce manque par une écriture manuelle de base de données en production.

### Parcours recommandé avant le pilote

1. L’établissement crée ou retrouve la fiche élève. Les doublons de nom déclenchent uniquement l’avertissement D45 ; aucune fusion automatique.
2. Une personne habilitée vérifie l’identité et le canal de contact communiqué. Ne jamais afficher des informations scolaires pour confirmer l’existence d’un dossier à un demandeur non authentifié.
3. L’établissement invite ou provisionne le compte élève dans son tenant, avec rôle `STUDENT` et membership actif. L’élève ou son responsable définit un secret individuel via une activation sûre ; aucun mot de passe partagé de classe.
4. `ADMIN` lie le compte à la fiche du même tenant. Les tentatives de liaison en doublon sont refusées et tracées.
5. L’élève se connecte depuis le lien EduNova de l’établissement. Si plusieurs établissements sont associés au compte, il choisit le contexte tenant ; sinon il arrive directement sur son espace.
6. L’espace n’affiche que ses propres données autorisées : résultats et présences de l’élève, et bulletins officiellement publiés. Les résultats absents restent distincts d’un zéro ; aucun libellé académique n’est inventé.
7. Compte non activé, liaison absente/révoquée, session expirée ou réseau indisponible donnent des états distincts et une marche à suivre ; aucune donnée scolaire personnelle n’est mise en cache hors ligne dans le parcours actuel.

Les règles de vérification d’identité, d’invitation, de récupération de compte, de gestion des élèves mineurs et de révocation du `StudentUserLink` doivent encore être décidées/implémentées. En conséquence, le flux recommandé est la cible de conception ; ne pas le présenter comme déjà disponible.

## Système visuel EduNova

### Direction

Une interface d’administration calme, lisible et dense juste ce qu’il faut : pétrole/bleu-vert pour la marque et les actions, fond gris très clair, surfaces blanches, typographie sans empattement, contrastes sémantiques cohérents. Le tableau de bord peut être plus expressif ; les portails famille/élève/professeur doivent être plus simples et adaptés au mobile, tout en gardant couleurs et composants de base.

### Règles de composition

- Un seul titre `h1` descriptif par écran ; sous-titre court et contextualisé ; même composant partagé `PageHeader` sur les pages administratives.
- Sections métier dans des surfaces cohérentes, titres `h2`, actions associées à la section et priorité visuelle donnée au prochain geste utile.
- Contrôles, tableaux, alertes et boutons issus des tokens partagés (`tokens.css`) ; pas de nouvelle palette locale ni de styles inline ponctuels.
- Chaque chargement, liste vide, indisponibilité, refus d’accès et succès a un message explicite et une action de reprise si elle est sûre.
- Les actions irréversibles ou à effet financier sont distinguées visuellement et demandent confirmation ; l’historique des opérations reste visible.
- Mobile : pas de largeur fixe ; tableaux défilables ou présentés en cartes ; champs empilés ; cibles tactiles d’au moins 44 px ; navigation et focus clavier préservés.
- Couleurs jamais seules porteuses d’un état ; texte, icône ou badge nommé en complément. Respect de `prefers-reduced-motion`.

### Incrément appliqué

Un composant commun `PageHeader` est utilisé par Finance, Classes et Configuration scolaire. Il harmonise le niveau de titre, le libellé de contexte, le descriptif, le séparateur et le repli mobile. Les cartes métier et le reste des parcours évoluent par tranches pour préserver la navigation et les données.
