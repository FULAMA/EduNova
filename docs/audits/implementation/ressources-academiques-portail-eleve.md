# EduNova — Ressources académiques dans le portail élève

## Décision de source

La source retenue est **Wikiversité en français**, interrogée par son API MediaWiki publique. Elle publie des cours, leçons, exercices et autres supports d’apprentissage. Un essai réel de l’API sur « mathématiques » a renvoyé des pages pédagogiques, dont « Outils mathématiques pour la physique (PCSI) » et « Leçons de mathématiques par niveau ».

| Source examinée | Atout | Limite pour le premier écran élève |
|---|---|---|
| Wikiversité | Cours, leçons et exercices; résultats en français. | Contenu communautaire de qualité variable, sans alignement garanti sur le programme de chaque école. |
| Wikilivres | Livres et chapitres libres, dont certains supports scolaires. | La recherche de mathématiques testée remontait aussi de la documentation LaTeX et de programmation. |
| OpenAlex | Catalogue riche de travaux de recherche et métadonnées ouvertes. | Conçu autour de publications de recherche, donc moins adapté aux leçons scolaires; l’usage applicatif à plus grande échelle dépend aussi de budgets et clés d’API. |

La recherche MediaWiki documentée par Wikimédia permet d’obtenir les pages correspondantes par `action=query&list=search`. Les appels publics restent soumis à des limites d’usage; EduNova identifie son client avec un `User-Agent`, fait un appel par recherche demandée, limite les résultats, fixe un délai maximal et transmet `maxlag=5`. Les limites et consignes peuvent évoluer.

## Parcours ajouté

Dans **Espace élève → Ressources académiques**, l’élève saisit une matière ou un thème (par exemple « fractions », « conjugaison » ou « biologie »), puis appuie sur **Rechercher**. Les résultats affichent un titre, un court extrait, la source et un lien externe vers la page complète. L’écran distingue chargement, absence de résultat, erreur de recherche et catalogue indisponible.

L’API n’envoie à Wikiversité que le thème écrit dans le champ. Aucun identifiant de l’élève, établissement, note, classe ou dossier n’est joint à cette recherche. Le formulaire indique de ne saisir aucune donnée personnelle.

Les pages sont ouvertes dans un nouvel onglet. Le module ne copie ni ne conserve leur contenu complet; il attribue la source et renvoie vers la licence de partage de Wikiversité, en rappelant que les conditions propres à chaque page doivent être vérifiées.

## Protection et limites

- Route accessible aux membres ayant le rôle `STUDENT`; le client web appelle le backend EduNova authentifié.
- Domaine amont fixe (`fr.wikiversity.org`), namespace principal uniquement, requête comprise entre 2 et 120 caractères, au plus 8 résultats.
- L’API amont reçoit la recherche saisie. Les élèves ne doivent pas y inscrire d’informations personnelles.
- Une panne, un délai dépassé, une réponse invalide ou un ralentissement amont devient une réponse HTTP 503 avec reprise suggérée. Aucun résultat fictif ou cache ancien n’est affiché.
- Les ressources ne sont pas validées ni classées selon le programme officiel, le niveau exact, l’âge, la qualité pédagogique ou la disponibilité réseau de chaque école. L’établissement et l’élève doivent vérifier la pertinence avant usage en classe.
- Aucun réglage d’établissement, secret, fichier de données, schéma, migration ou base existante n’a été modifié pour ce module.

## Vérifications

- Test réel ponctuel de l’API Wikiversité pour une recherche de mathématiques : réponses françaises reçues.
- Backend : `tests/integration/test_academic_resources_http.py` et `tests/integration/test_student_portal_http.py` — **13 réussis**.
- Interface : `StudentPortalPage.test.tsx` — **6 réussis**.
- Vérification des types TypeScript (`npx tsc -b --pretty false`) : **OK**.
- Ruff, compilation Python sur les fichiers concernés et `git diff --check` : **OK**.

## Sources consultées

- [API:Search de MediaWiki](https://www.mediawiki.org/wiki/API:Search)
- [Limites des API Wikimedia](https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits)
- [Réutilisation et citation des contenus de Wikiversité](https://fr.wikiversity.org/wiki/Wikiversit%C3%A9:Citation_et_r%C3%A9utilisation_du_contenu_de_Wikiversit%C3%A9)
- [Wikiversité : à propos](https://fr.wikiversity.org/wiki/Wikiversit%C3%A9:%C3%80_propos_de_Wikiversit%C3%A9)
- [OpenAlex : authentification et budgets d’utilisation](https://help.openalex.org/api/authentication/)

**État :** module implémenté et validé par les tests ciblés; déploiement et usage terrain non évalués.  
**Commit / push :** aucun.
