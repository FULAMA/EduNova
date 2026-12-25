# Reconstruction de la grille source

Date de revue : 2026-12-25. Cette reconstruction cite la grille historique; elle ne la modifie pas.

Source principale : deliverables/edunova-gtse-1500/gtse-1500-grille-notation-produit-20-dimensions.md. Source complémentaire : deliverables/edunova-gtse-1500-customization-audit/11-grille-notation-complementaire.md. La grille GTSE-1500 d'origine contient aussi les scénarios d'acceptation et le principe qu'un risque critique peut faire échouer le verdict indépendamment du total.

| Dimension | Poids publié | Niveau de preuve défini par la source | Source |
|---|---:|---|---|
| Vision/positionnement | 3 | utilisateurs, valeur et périmètre approuvés; aucune note actuelle | grille GTSE, ligne 1 |
| Couverture fonctionnelle | 6 | workflows complétés et acceptés | grille GTSE, ligne 2 |
| Gestion académique | 7 | cycle setup → présences → notes → délibération → bulletin → promotion | grille GTSE, ligne 3 |
| Admissions/élèves | 6 | admission, réinscription, transfert et provenance | grille GTSE, ligne 4 |
| Finance | 8 | frais, allocation, versements, reçu, correction et clôture | grille GTSE, ligne 5 |
| RH | 5 | personnel, remplacement, congé, paie et archivage | grille GTSE, ligne 6 |
| UX/UI | 6 | réussite, temps, erreurs et accessibilité par rôle | grille GTSE, ligne 7 |
| Workflows | 5 | état, approbation, idempotence et reprise | grille GTSE, ligne 8 |
| Permissions | 6 | accès permis/refusé, moindre privilège et révocation | grille GTSE, ligne 9 |
| Portails | 4 | associations vérifiées, portée de publication et mobile | grille GTSE, ligne 10 |
| Architecture | 5 | preuves de transaction et déploiement | grille GTSE, ligne 11 |
| Multi-tenancy | 7 | isolation adversariale de toutes surfaces | grille GTSE, ligne 12 |
| Sécurité | 7 | menace, clés, auth, incident et audit | grille GTSE, ligne 13 |
| Intégrité données | 7 | unicité, snapshots, absence d'écriture partielle/doublon | grille GTSE, ligne 14 |
| Fiabilité | 5 | reprise, restauration et SLO | grille GTSE, ligne 15 |
| Offline | 4 | queue, réouverture, changement de compte | grille GTSE, ligne 16 |
| Mobile | 3 | matrice d'appareils, accessibilité et tâches | grille GTSE, ligne 17 |
| Interopérabilité | 4 | mapping, provenance, rapprochement et reprise | grille GTSE, ligne 18 |
| Reporting | 3 | définition, source, devise et fraîcheur | grille GTSE, ligne 19 |
| IA | 4 | consentement, tenant, outils autorisés et panne | grille GTSE, ligne 20 |

**Reconstitution : 20 dimensions uniques, poids tous strictement positifs, somme = 105.** Le document source affirme « total 100 »; cette assertion est fausse. Aucun poids n'est manquant et aucun numéro/nom du tableau ne se répète. Le niveau de preuve par dimension est une exigence attendue, pas une preuve obtenue ni une note.

La grille source donne les niveaux 0–5 et précise documentation seule max 1, absence de preuve de production max 3; le protocole détaillé et les ambiguïtés sont audités dans 06.
