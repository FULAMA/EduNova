# Catalogue de simulations métier

Spécifications futures, **aucun scénario exécuté**. Utiliser exclusivement tenant et dossiers synthétiques dans un environnement jetable. Conserver les traces demandées dans le plan des preuves.

| ID | Parcours et validations | Effets attendus | Erreurs à provoquer | Preuve |
|---|---|---|---|---|
| SIM-01 | ADMIN crée tenant/école, année, cycles, classes, périodes; vérifier dates et prérequis | configuration isolée, brouillon puis activation autorisée | année qui chevauche/règle locale absente | API/UI trace, audit, UAT d'un admin novice |
| SIM-02 | Direction crée policy de promotion candidate, précise portée/dates et reviewer | version immuable après approbation, anciens résultats inchangés | seuil impossible, scope d'un autre tenant, approbation manquante | DB disposable, versions, compare avant/après |
| SIM-03 | Responsable modifie barème d'évaluation et lance preview | écarts d'élèves calculés sans write, source/dataset hashé | échelle hors plage, policy change pendant preview | diff DB vide, calcul oracle, capture/reviewer |
| SIM-04 | Direction publie policy de notation acceptée | nouveaux calculs attachés à version correcte; bulletin passé identique | double publication, version source obsolète | tests API/transaction, snapshot hash avant/après |
| SIM-05 | Comptable configure frais/réduction/échéance/devise, preview puis publication | assignments snapshot version/date; paiements existants préservés | devise incohérente, double assignment, permission insuffisante | rapprochement totals, journal et allow/deny |
| SIM-06 | Admin personnalise bulletin via éventuel template borné | champs approuvés, aperçu fidèle; bulletin publié conserve son snapshot | variable interdite, publication avec student mismatch | PDF de test, hashes, tenant/access assertions |
| SIM-07 | Direction crée module personnalisé relié aux élèves/classes | fiche annexe explicite, relations du tenant courant, pas d'écriture dans registre étudiant | clé/target inconnu, valeur invalide, sensitive field | API test, tenant checks, revue privacy |
| SIM-08 | Admin modifie permissions d'un membre | override limité, raison/date fin, audit; autres rôles inchangés | cible autre tenant, clé permissions.manage | réponses 403/422, audit rows, matrice |
| SIM-09 | Direction accorde délégation temporaire puis la révoque en session active | expiration/révocation effectives au serveur, toute action trace l'acteur | durée excessive, autodelegation, concurrent revoke/publish | tests course, API logs, allow/deny |
| SIM-10 | Auteur demande preview puis approbateur différent publie policy | preview identifiée et publication seulement du hash approuvé | auteur tente self-approval ou candidate changée | audit chain, rejected/published versions |
| SIM-11 | Candidate a portée/période/valeurs incompatibles | validation serveur rejette avant commit; active stable | DB constraint, field unknown, invalid reference | transaction rollback, état avant/après |
| SIM-12 | Admin consulte config d'un deuxième tenant via ID direct | refus/404 sans divulgation; aucune donnée dans logs externes | ID connu, relation custom croisée, cache chaud | HTTP adversarial, DB/trace tenant A+B |
| SIM-13 | École restaure une version de configuration précédente | nouvelle version de retour; bulletins, paiements, audit historiques inchangés | ancienne version dépend d'un champ supprimé | manifest/diff, version monotone, restore rehearsal |
| SIM-14 | Release SaaS rend un champ de config obsolète | préflight identifie config; migration dry-run puis revue, release bloquée si incompatible | valeur inconnue et transform impossible | rapport compat N/N+1 et rollback rehearsal |
| SIM-15 | École exporte config et importe dans staging d'un tenant indépendant | manifeste sans PII/secrets et mapping de IDs symboliques; preview seule | package falsifié, version inconnue, collision tenant | hash/signature, DLP scan, test isolation et UAT |

## Passage

Un scénario passe uniquement si résultat métier, invariants et preuves sont observés sur environnement de test annoncé. Une simulation de maquette, un composant React ou un appel d'API seul ne vaut pas validation métier. Les vrais tenants, bases utilisateur et données d'élèves sont exclus.
