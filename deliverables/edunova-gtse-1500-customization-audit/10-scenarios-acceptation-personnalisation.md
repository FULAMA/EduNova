# 20 scénarios d'acceptation de la personnalisation

Tous les scénarios sont des cas à exécuter plus tard sur environnement jetable avec jeux synthétiques. Statut actuel = NOT_TESTED sauf précision de code ci-dessous. Aucun test de cette liste n'a été lancé.

| ID | Acteurs, préconditions et étapes | Attendu / invariants / preuve | PASS/FAIL et statut |
|---|---|---|---|
| CUS-01 | ADMIN configure année, dates et périodes; sauvegarde | dates cohérentes, même tenant, revue lisible; trace DB/API + vidéo tâche | Pass si cohérent et tâche UAT; PARTIAL / NOT_TESTED |
| CUS-02 | ADMIN modifie barème en candidat | nouvelle version, bornes et portée validées | Pass si ancien actif inchangé; PARTIAL / NOT_TESTED |
| CUS-03 | Direction compare ancien/nouveau sur seed synthétique | écarts élève/classes justifiés, aucune écriture métier | Pass si preview read-only reproductible; NOT_FOUND / NOT_TESTED |
| CUS-04 | Autorisé publie le barème | nouvel effet daté; auteur/version liés au calcul | Pass si historique exact; activation existe, liens exhaustifs NOT_TESTED |
| CUS-05 | Secrétariat ajoute champ personnalisé d'inscription | champ validé, clairement tenant/local, données récupérables | Module fiche custom existe, champ natif inscription NOT_FOUND |
| CUS-06 | Direction configure workflow admission | étapes/approbateur/invariants vérifiés | Pass si transition autorisée seulement; Workflow Builder NOT_FOUND |
| CUS-07 | Direction personnalise tableau de bord | widget autorisé filtré tenant, préférence persistante | Dashboard Builder NOT_FOUND |
| CUS-08 | Responsable crée un modèle de bulletin | preview fidèle, champs non autorisés absents | Template Builder NOT_FOUND |
| CUS-09 | Admin configure notifications d'événement | règles, consentement, retries/UNKNOWN clairs | Rules Builder NOT_FOUND |
| CUS-10 | Admin restaure config précédente | nouvelle version, audit et version historique inchangés | restore de configuration NOT_FOUND |
| CUS-11 | SaaS déprécie un paramètre | avertissement, date, migration reproductible | Pass si aucune config active rendue invalide silencieusement; NOT_FOUND |
| CUS-12 | Publier paramètre incompatible | validateur bloque avant mutation | Pass si active config intacte; moteur transverse NOT_FOUND |
| CUS-13 | Caissier tente changement financier | 403 et audit minimal, aucun changement | RBAC finance existe dans routes/billing; ce test non exécuté |
| CUS-14 | Admin tente de désactiver tenant check ou audit | refus serveur | invariants codés hors builder selon routes/domain; non exécuté |
| CUS-15 | Export puis import dans environnement isolé | manifeste sans PII, hashes, références remappées, validation seule | export/import config NOT_FOUND |
| CUS-16 | Deux tenants avec politiques distinctes | aucune donnée, référence, cache ou export croisé | tenant clauses visibles dans sources; adversarial NOT_TESTED |
| CUS-17 | Candidate invalide | rejet atomique, active ne change pas | domain/DB checks locaux existent; publication transversale NOT_FOUND |
| CUS-18 | Permission révoquée pendant l'édition | commit refusé et candidate conservée ou clairement annulée | sémantique de course à prouver; NOT_TESTED |
| CUS-19 | Deux admins éditent la même config | conflit explicite via version attendue, aucun last-write-wins caché | academic create transactionnel; update concurrency UI/API à vérifier |
| CUS-20 | Retour après mauvaise publication | nouvelle version de restauration; bulletins, paiements et audit historiques inchangés | exigences documentées; mécanisme général NOT_FOUND |

Pour chaque PASS futur : conserver run/build, seed hash, tenant, horodatage, captures/trace API, assertions DB autorisées, acteur/reviewer et résultat. Ne jamais noter PASS sur une maquette.
