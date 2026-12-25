# Décisions ouvertes avant implémentation

| ID | Question | Répondant requis | Option candidate / condition |
|---|---|---|---|
| DEC-01 | Quelle politique académique chaque école doit-elle configurer et à quelle date d'effet? | direction académique de chaque école + produit | règles sources signées; ne pas inventer les seuils par défaut |
| DEC-02 | Qui crée, revoit, approuve, publie, archive et restaure pour académique/finance/RH? | école + sécurité + product owner | RACI distinct; auteur≠approbateur pour actions critiques si validé |
| DEC-03 | Les academic record/bulletin snapshots doivent-ils porter chaque source policy version? | CTO/domain academic/DB | requis recommandé pour audit; analyser migration/legacy/quarantaine |
| DEC-04 | Les custom modules acceptent-ils santé, famille, identité mineur ou RH? | privacy/legal + école | défaut le plus sûr : refuser catégories sensibles, seulement après décision |
| DEC-05 | Existe-t-il un besoin client démontré pour fields natifs, report/dashboard/document builders? | product/recherche clients | fournir fréquence, utilisateurs, contournements actuels et coût support |
| DEC-06 | Quel est le contrat de version/concurrence multi-SQLite/PostgreSQL? | DB/architecture | compare repository transactions; tests jetables avant choisir |
| DEC-07 | Quelle durée conservation par tenant/config/audit/export? | juridique/local + école | D2 signé, aucune politique de purge inventée |
| DEC-08 | Peut-on exporter/importer des définitions? Quel est le contrat d'offboarding? | produit/SaaS/privacy | paquet sans PII/secrets, IDs symboliques, manifest versionné |
| DEC-09 | Quelles capacités entrent dans le registry commun, si une enveloppe existe? | architecture/domain owners | ne partager que métadonnées; ne pas déplacer validation au registry |
| DEC-10 | Quels seuils performance/quotas sont acceptables? | ops + écoles pilotes | basés sur mesures GTSE jetables et coût, pas sur nombre 1500 seul |
| DEC-11 | Comment obtenir une approbation qui reste valide après modification candidate? | security/product | hash candidate + invalidation par modification; reviewer ratifie |
| DEC-12 | Quel score et poids officiel retenir après détecter total 105? | propriétaire produit + évaluateurs GTSE | décider: corriger grille de base ou compléter; garder score absent jusque-là |
| DEC-13 | Quel protocole de preview peut traiter des données réelles? | privacy/legal/security | synthétique par défaut; toute donnée réelle minimisée/autorisation écrite |
| DEC-14 | Les années/périodes/structures peuvent-elles s'exporter entre écoles? | directions + product | policy locale indépendante, mappage et validation; pas de duplication automatique |

Ces décisions ne sont pas remplacées par la recommandation d'architecture. Fermer celles qui affectent le domaine avant développement; les dispositions légales demandent sources et avis compétents.
