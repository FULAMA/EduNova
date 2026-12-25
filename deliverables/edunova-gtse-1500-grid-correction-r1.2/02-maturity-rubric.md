# Référentiel candidat de maturité 0–5 et d’évidence

**Statut : proposition à ratifier.** Il s’agit d’un barème documentaire, pas d’une note EduNova. Chaque dimension est évaluée au niveau le plus élevé dont toutes les conditions sont prouvées. Une simple déclaration ou la présence d’une route/composant ne suffit pas.

## Contrat d’attribution

- Évaluer une capacité délimitée, une version/build, un tenant/périmètre et une période.
- Enregistrer l’ID de preuve, l’origine, la date, l’environnement, le scénario, le résultat, l’auteur et le reviewer.
- Les niveaux sont cumulatifs : un niveau supérieur exige les niveaux précédents et ses conditions propres.
- Niveau 0 signifie que l’évaluation a établi une absence explicite ou une capacité non conçue dans le périmètre recherché. **Absence de preuve seule = `NOT_SCORED`, pas zéro.**
- `NOT_SCORED` est exclu du numérateur et du dénominateur d’un résultat calculable; le rapport publie couverture et poids non scorés. Aucun remplacement par zéro, moyenne ou estimation. Si une dimension critique est NOT_SCORED, le verdict global est « non déterminable » ou bloqué selon politique ratifiée.
- Une anomalie bloquante (fuite tenant, paiement dupliqué, perte de dossier, restore invalide ou règle légale non sourcée) impose FAIL séparément du score; la compensation pondérée ne l’efface pas.
- Aucun plafond général fondé sur la seule « preuve de production » ne s’applique au niveau 4. Niveau 4 est une validation métier contrôlée avant ou après déploiement; niveau 5 seul exige usage réel mesuré. Toute politique institutionnelle contraire doit être arbitrée explicitement.

## Niveaux

| Niveau | Définition et conditions obligatoires | Preuves acceptées | Preuves insuffisantes / refus | Rétrogradation | Exemple EduNova |
|---:|---|---|---|---|---|
| 0 | Après recherche documentée dans le périmètre, la capacité est absente ou explicitement non conçue; recherche bornée et versionnée. | Inventaire daté, parcours et dépôt examinés, périmètre/termes de recherche, confirmation du responsable. | Aucune recherche; échantillon trop réduit; absence de preuve (→ NOT_SCORED). | Une implémentation nouvelle fait sortir de 0; preuve d’absence initiale conservée. | L’inventaire de la version ne contient pas de flux de restauration de configuration et la recherche ciblée est consignée. |
| 1 | Une règle, conception ou procédure est écrite et attribuable; aucune exécution ne prouve le comportement. | Spécification versionnée avec propriétaire et périmètre. | Maquette seule sans règle; intention orale; doc non datée. | Retirer si le document est retiré, non applicable ou contredit par la version évaluée. | Document décrivant l’inscription sans preuve qu’elle marche. |
| 2 | La capacité est implémentée dans le build évalué et reliée au contrat métier; pas encore de test reproductible réussi. | Commit/build exact, chemin d’implémentation, configuration/version, revue statique de la logique. | Route/composant trouvé seul; code mort; test seulement présent mais non exécuté; statut d’implémentation non relié au build. | Échec de compilation, chemin inaccessible dans la version, feature flag désactivé ou regression prouvée. | Formulaire de frais et endpoint présents dans le build identifié, sans résultat de test. |
| 3 | Un comportement technique reproductible réussit avec oracle et environnement jetable. Nature du test explicitée. | Unit, intégration DB, API HTTP ou E2E navigateur (chacun étiqueté); commande/run ID, seed, assertions, logs, résultat, build. | Nom de test sans exécution; test unitaire décrit comme E2E; démo manuelle sans protocole; données persistantes non isolées. | Échec reproductible sur le même build; test devenu non applicable; dépendance de preuve invalide. | Test d’intégration jetable prouvant allocation d’un versement et solde résiduel. |
| 4 | Parcours métier représentatif accepté par des utilisateurs/mandataires définis; critères d’acceptation passés ou écarts explicitement acceptés; approbation datée et traçable. | Procès-verbal UAT, profils, scénarios, dataset, build, résultats, écarts, signataires et autorité de signature. | Signature sans scénarios/résultats; QA technique seul; approbateur sans mandat établi; simple démonstration. | Révocation, écart critique découvert, règles changées, ou version non correspondante. | Secrétariat et direction signent le parcours admission→inscription→affectation classe dans un environnement recette. |
| 5 | Capacité utilisée en conditions réelles mesurées sur période et périmètre déclarés; continuité, sécurité et incidents inclus; aucun incident critique ouvert. | Journaux/agrégats autorisés, fenêtre, volumes, tenants, taux, SLO, incidents, restauration/continuité, changements et revue opérationnelle. | UAT; pilote non mesuré; une capture d’écran; témoignage; moyenne sans dénominateur/période; données sensibles non nécessaires. | SLO enfreint, incident critique, mesure expirée, dérive de périmètre, preuves invalidées ou régression. | Usage réel de la clôture de caisse sur une période ratifiée, rapproché aux reçus et incidents, sans exposer de données élèves. |

## Typologie des preuves

- **Unitaire :** fonction isolée et oracle; ne valide ni DB ni HTTP.
- **Intégration :** composants ensemble avec dépendance réelle/jetable, par exemple transaction SQLite/PostgreSQL; ne prouve pas le navigateur.
- **API :** requête/réponse HTTP, auth, permissions, tenant et effets persistés; ne prouve pas l’UX.
- **E2E navigateur :** navigateur automatisé ou observé traversant l’interface; ne vaut pas automatiquement UAT.
- **UAT :** critères métier exécutés et acceptés par des personnes habilitées; ne prouve pas l’exploitation durable.
- **Exploitation réelle :** observations de production autorisées avec période, volume, sécurité, incidents et objectifs; seule voie au niveau 5.

## Comparabilité entre évaluateurs

Deux évaluateurs indépendants remplissent le même formulaire, choisissent le niveau le plus élevé entièrement démontré et citent les preuves. Écart d’un niveau ou plus : aucun score combiné avant adjudication documentée par un troisième reviewer. La preuve partagée a une dimension propriétaire unique; ailleurs elle n’est qu’un renvoi contextuel non scoré. Définition des seuils opérationnels et désignation des rôles restent à ratifier.
