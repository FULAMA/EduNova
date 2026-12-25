# Revue CTO — personnalisation EduNova

## Objet et verdict de synthèse

Cette revue transforme l'audit de personnalisation publié en backlog vérifiable. Aucune implémentation, exécution de test, migration ou manipulation de base n'a été faite.

**Verdict recommandé : NOT ENOUGH EVIDENCE.** Le code comporte des capacités configurables locales aux domaines et un constructeur de modules annexes. L'autonomie complète, les parcours de publication et la compatibilité en mise à jour ne sont pas validés dans un parcours métier réel. Les éléments analysés ne justifient pas de construire maintenant une plateforme universelle de builders.

## Ce que la revue confirme

- Capacités source présentes mais non exécutées ici : politiques académiques versionnées; identité visuelle par tenant avec audit; catalogue de frais et snapshots; modules annexes et enregistrements; RBAC/délégations; flux de secrétariat, rapports de direction, publication de bulletins.
- Les limites métier restent dans des modèles/domaines spécialisés; les écrans de configuration et la gouvernance sont hétérogènes.
- Aucun élément consulté n'atteint le niveau « validé dans un parcours métier réel ». Aucun test de cette mission n'a été exécuté.
- Le dossier GTSE contient une contradiction arithmétique sur la grille 20 dimensions : les poids publiés totalisent 105, pas 100. La table complémentaire reproduit aussi un sous-total erroné. Voir 02 pour une proposition de correction à ratifier.

## Trois décisions de produit

1. Faire passer l'Horizon A avant d'ajouter des capacités de publication à fort impact : permission, audit, version et comportement historique démontrés dans chaque domaine.
2. Pour l'Horizon B, livrer un parcours guidé par domaine avec aperçu sans écriture et publication contrôlée. Ne pas exposer un moteur de règles arbitraire.
3. N'engager l'Horizon C que sur demande vérifiée de plusieurs écoles, des contrats de migration compatibles et une mesure d'usage/support.

## Premier lot qu'une nouvelle décision CTO pourrait autoriser

Un lot de **preuve et contrat**, avant migration ou construction de moteur : confirmer le cycle policy académique et frais, lier la version appliquée aux résultats/affectations, spécifier un preview read-only, les approbateurs, le journal et les critères d'historique. Puis autoriser une campagne sur base jetable. Ce document n'autorise pas ce travail ni son implémentation.

## Lecture pour le produit

Le principe « Simple pour tous. Puissant pour ceux qui veulent aller plus loin. » conduit à masquer les réglages avancés au quotidien, proposer quelques assistants métier sûrs, et interdire scripts, SQL, expressions libres ou éditeur de workflow général. Les statuts et preuves se trouvent en 03; backlog complet en 05; arbitrage d'architecture en 06.
